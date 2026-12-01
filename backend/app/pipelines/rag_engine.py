"""Hybrid OCR + Embedding + BM25 + Reranker + DeepSeek Citation RAG Engine."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from typing import Any, Dict, List

import fitz  # PyMuPDF
from sqlalchemy.orm import Session

from evren_sdk import EvrenClient

from ..db import DocChunk, Document, Incident


def _tokenize_tr(text: str) -> List[str]:
    return [t for t in re.split(r"[^0-9a-zA-ZçğıöşüÇĞİÖŞÜ]+", text.lower()) if len(t) > 1]


def _chunk_page_text(text: str, page_num: int) -> List[Dict[str, Any]]:
    """Split a page cleanly by Turkish 'Madde' / section headings or ~550-char paragraphs."""
    blocks = re.split(r"(?=\bMadde\s+\d+\b|\bBÖLÜM\s+\d+\b)", text.strip())
    chunks: List[Dict[str, Any]] = []
    for blk in blocks:
        blk = blk.strip()
        if len(blk) < 25:
            continue
        first_line = blk.splitlines()[0][:120]
        chunks.append({"page_num": page_num, "section_title": first_line, "content": blk})
    if not chunks and text.strip():
        chunks.append({"page_num": page_num, "section_title": f"Sayfa {page_num}", "content": text.strip()})
    return chunks


def _cosine(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


async def ingest_pdf(
    db: Session,
    client: EvrenClient,
    pdf_bytes: bytes,
    filename: str,
    title: str | None = None,
) -> Dict[str, Any]:
    """Extract PDF pages (with dots-ocr fallback for scanned pages), embed, and store in SQLite."""
    doc_fitz = fitz.open(stream=pdf_bytes, filetype="pdf")
    all_chunks: List[Dict[str, Any]] = []
    page_count = len(doc_fitz)

    for idx, page in enumerate(doc_fitz, start=1):
        txt = page.get_text("text").strip()
        if len(txt) < 30:
            # Scanned page fallback via EVREN dots-ocr
            pix = page.get_pixmap(dpi=150)
            txt = await client.multimodal.ocr(pix.tobytes("png"), filename=f"{filename}_p{idx}.png", model="dots-ocr")
        all_chunks.extend(_chunk_page_text(txt, idx))
    doc_fitz.close()

    embeddings = await client.rag.embed([c["content"] for c in all_chunks], model="qwen3-embedding-8b")

    doc_row = Document(
        title=title or filename,
        filename=filename,
        page_count=page_count,
        chunk_count=len(all_chunks),
    )
    db.add(doc_row)
    db.flush()

    for c, emb in zip(all_chunks, embeddings):
        db.add(
            DocChunk(
                document_id=doc_row.id,
                page_num=c["page_num"],
                section_title=c["section_title"],
                content=c["content"],
                embedding_json=json.dumps(emb),
            )
        )
    db.commit()
    return {
        "id": doc_row.id,
        "title": doc_row.title,
        "filename": doc_row.filename,
        "page_count": doc_row.page_count,
        "chunk_count": doc_row.chunk_count,
    }


async def hybrid_query(
    db: Session,
    client: EvrenClient,
    question: str,
    top_k: int = 4,
) -> Dict[str, Any]:
    """Hybrid Vector + BM25 retrieval -> qwen3-reranker-8b -> deepseek-v4.1-flash answer with citations."""
    chunks = db.query(DocChunk).all()
    if not chunks:
        return {"answer": "Henüz indekslenmiş bir yönetmelik dokümanı bulunmuyor.", "citations": []}

    docs_map = {d.id: d for d in db.query(Document).all()}
    q_emb = (await client.rag.embed([question], model="qwen3-embedding-8b"))[0]
    q_tokens = _tokenize_tr(question)

    # Compute BM25-style TF overlap + cosine similarity
    scored = []
    for ch in chunks:
        vec = json.loads(ch.embedding_json)
        cos = _cosine(q_emb, vec)
        d_tokens = Counter(_tokenize_tr(ch.content))
        bm25 = sum(min(2.0, d_tokens[t]) for t in q_tokens) / (len(q_tokens) or 1)
        # Prefix match boost for Turkish agglutinative stems (e.g. baret / baretsiz)
        stem_hits = sum(
            1 for qt in q_tokens if len(qt) >= 4 and any(dt.startswith(qt[:4]) for dt in d_tokens)
        ) / (len(q_tokens) or 1)
        hybrid_score = 0.45 * cos + 0.35 * min(1.0, bm25) + 0.20 * stem_hits
        scored.append((hybrid_score, ch))

    scored.sort(key=lambda x: x[0], reverse=True)
    candidates = [ch for _, ch in scored[: max(top_k * 2, 6)]]

    reranked = await client.rag.rerank(
        query=question,
        documents=[c.content for c in candidates],
        model="qwen3-reranker-8b",
        top_n=top_k,
    )
    selected = [candidates[r["index"]] for r in reranked if r["index"] < len(candidates)] or candidates[:top_k]

    citations = []
    ctx_blocks = []
    for i, ch in enumerate(selected, start=1):
        d = docs_map.get(ch.document_id)
        doc_title = d.title if d else "Doküman"
        citations.append(
            {
                "ref": i,
                "document": doc_title,
                "page": ch.page_num,
                "section": ch.section_title,
                "excerpt": ch.content[:240],
            }
        )
        ctx_blocks.append(f"[{i}] ({doc_title}, Sayfa {ch.page_num}): {ch.content}")

    if client.config.demo_mode:
        top_c = citations[0]
        answer = (
            f"**Mevzuat Özeti ({top_c['document']} — Sayfa {top_c['page']}):**\n\n"
            f"{selected[0].content}\n\n"
            f"*Kaynaklar: " + ", ".join(f"[{c['ref']}] Sayfa {c['page']}" for c in citations) + "*"
        )
    else:
        prompt = (
            "Aşağıdaki resmi yönetmelik parçalarına dayanarak soruyu net, maddeli ve Türkçe yanıtla. "
            "Her iddianın sonuna [1], [2] şeklinde kaynak numarası ekle.\n\n"
            f"Kaynaklar:\n" + "\n\n".join(ctx_blocks) + f"\n\nSoru: {question}"
        )
        res = await client.llm.chat([{"role": "user", "content": prompt}], model="deepseek-v4.1-flash")
        answer = res["choices"][0]["message"]["content"]

    return {"answer": answer, "citations": citations}


async def generate_audit_report(db: Session, client: EvrenClient) -> Dict[str, Any]:
    """Generate a full Turkish shift audit report linking live SQLite incidents to regulation citations."""
    incidents = db.query(Incident).order_by(Incident.id.desc()).limit(25).all()
    kritik = sum(1 for i in incidents if i.stage2_verdict == "KRITIK")
    orta = sum(1 for i in incidents if i.stage2_verdict == "ORTA")
    yanlis = sum(1 for i in incidents if i.stage2_verdict == "YANLIS_ALARM")
    bekleyen = sum(1 for i in incidents if i.stage2_verdict == "BEKLEMEDE")

    rag_ctx = await hybrid_query(db, client, "baret zorunluluğu pcb kısa devre yangın duman prosedürleri", top_k=3)

    lines = [
        "# EVREN-Sentinel Vardiya Denetim & Uyumluluk Raporu",
        "",
        "## 1. Yönetici Özeti",
        f"- **Toplam Kayıtlı Olay:** {len(incidents)}",
        f"- **Kritik İhlal / Hata:** {kritik} | **Orta:** {orta} | **Yanlış Alarm:** {yanlis} | **Beklemede:** {bekleyen}",
        "",
        "## 2. Tespit Edilen Olaylar",
    ]
    if not incidents:
        lines.append("- Bu vardiyada henüz olay kaydı bulunmamaktadır.")
    else:
        for inc in incidents:
            lines.append(
                f"- **#{inc.id} [{inc.stage2_verdict}] {inc.display_tr}** (`{inc.tr_label}`, "
                f"Takip ID #{inc.track_id}, Güven: %{int(inc.confidence*100)}) — {inc.stage2_reason or 'Beklemede'}"
            )
    lines.extend(
        [
            "",
            "## 3. İlgili Yönetmelik Maddeleri (Hibrit RAG)",
            rag_ctx["answer"],
            "",
            "---",
            "*EVREN-Sentinel • Yerli Yapay Zekâ Altyapısı ile üretilmiştir.*",
        ]
    )
    return {
        "markdown": "\n".join(lines),
        "summary": {"total": len(incidents), "kritik": kritik, "orta": orta, "yanlis_alarm": yanlis},
        "citations": rag_ctx["citations"],
    }
