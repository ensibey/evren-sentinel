"""Turkish Voice Command pipeline: ASR (qwen3-asr-1.7b) -> DB+RAG -> TTS (voxcpm2)."""

from __future__ import annotations

import base64
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from evren_sdk import EvrenClient

from ..db import Incident
from .rag_engine import hybrid_query


async def process_voice_command(
    db: Session,
    client: EvrenClient,
    audio_bytes: Optional[bytes] = None,
    text_override: Optional[str] = None,
    voice: str = "emre",
) -> Dict[str, Any]:
    if text_override and text_override.strip():
        transcript = text_override.strip()
    elif audio_bytes:
        transcript = await client.audio.transcribe(audio_bytes, model="qwen3-asr-1.7b")
    else:
        transcript = "Son kritik olayları ve ilgili yönetmelik maddesini özetle."

    incidents = db.query(Incident).order_by(Incident.id.desc()).limit(10).all()
    kritik_list = [i for i in incidents if i.stage2_verdict == "KRITIK"]
    rag_res = await hybrid_query(db, client, transcript, top_k=2)

    if incidents:
        latest = incidents[0]
        db_summary = (
            f"Sistemde {len(incidents)} kayıtlı olay var ({len(kritik_list)} tanesi Kritik). "
            f"Son kayıt: {latest.display_tr}, durum {latest.stage2_verdict}."
        )
    else:
        db_summary = "Sistemde henüz kayıtlı ihlal bulunmuyor."

    if client.config.demo_mode:
        answer = f"{db_summary} İlgili mevzuat maddesine göre gerekli güvenlik ve kalite kontrol adımları uygulanmalıdır."
    else:
        prompt = (
            f"Sen EVREN-Sentinel sesli komuta asistanısın. Kısa ve net (en fazla 2 cümle) Türkçe yanıt ver.\n"
            f"Canlı olay özeti: {db_summary}\n"
            f"Yönetmelik bilgisi: {rag_res['answer']}\n"
            f"Kullanıcı komutu: {transcript}"
        )
        chat = await client.llm.chat([{"role": "user", "content": prompt}], model="deepseek-v4.1-flash")
        answer = chat["choices"][0]["message"]["content"]

    wav_bytes = await client.audio.speak(answer[:300], voice=voice, model="voxcpm2")
    return {
        "transcript": transcript,
        "answer": answer,
        "citations": rag_res["citations"],
        "audio_base64": base64.b64encode(wav_bytes).decode("ascii"),
        "audio_mime": "audio/wav",
        "voice": voice,
    }
