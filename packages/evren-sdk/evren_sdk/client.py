"""Async EVREN SDK client covering LLM, VLM, OCR, RAG, Decision, Audio, and Vision."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import math
import struct
import wave
from typing import Any, Dict, List, Optional

import httpx

from .config import EvrenConfig
from .taxonomy import normalize_label


class BudgetExceededError(RuntimeError):
    """Raised when live API calls exceed `max_calls_per_session`."""


class EvrenAPIError(RuntimeError):
    """Raised when an EVREN API request fails after retries."""

    def __init__(self, status_code: int, message: str):
        super().__init__(f"EVREN API error ({status_code}): {message}")
        self.status_code = status_code
        self.message = message


def _synthesize_wav_48k(duration_sec: float = 0.8, freq_hz: float = 440.0) -> bytes:
    """Generate a valid 48 kHz mono 16-bit PCM WAV chime for demo mode."""
    sample_rate = 48000
    n_samples = max(1, int(sample_rate * duration_sec))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            t = i / sample_rate
            # Two-tone alert chime envelope
            f = freq_hz if t < duration_sec * 0.45 else freq_hz * 1.25
            env = min(1.0, t * 25.0) * min(1.0, (duration_sec - t) * 10.0)
            val = int(12000 * env * math.sin(2.0 * math.pi * f * t))
            frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _deterministic_embedding(text: str, dims: int = 128) -> List[float]:
    """Deterministic unit-normalized embedding vector with Turkish keyword boosts for offline demo RAG."""
    vec = [0.0] * dims
    tokens = [tok.strip(".,!?:;()[]{}\"'").lower() for tok in text.split() if tok.strip()]
    if not tokens:
        vec[0] = 1.0
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dims
        sign = 1.0 if (digest[2] % 2 == 0) else -1.0
        vec[idx] += sign * 1.0
        # Substring 3-grams improve fuzzy Turkish suffix matching (baret/baretsiz, yangin/yangindan)
        for j in range(max(0, len(tok) - 2)):
            g = tok[j : j + 3]
            gd = hashlib.sha256(g.encode("utf-8")).digest()
            gidx = int.from_bytes(gd[:2], "big") % dims
            vec[gidx] += 0.35
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


DEMO_MODELS: List[Dict[str, Any]] = [
    {"id": "deepseek-v4.1-flash", "category": "Chat / Reasoning", "context_length": 1000000},
    {"id": "glm-5.3", "category": "Chat / Reasoning", "context_length": 524288},
    {"id": "qwen3.8-flash-next", "category": "Chat / Agent", "context_length": 262144},
    {"id": "gemma-4-31b", "category": "Chat / Reasoning", "context_length": 262144},
    {"id": "qwen3-vl-30b", "category": "Vision / Video", "context_length": 262144},
    {"id": "qwen3-embedding-8b", "category": "Embedding", "context_length": 40960},
    {"id": "qwen3-reranker-8b", "category": "Rerank", "context_length": 4096},
    {"id": "qwen3-guard-4b", "category": "Guard", "context_length": 32768},
    {"id": "clef", "category": "Decision", "context_length": 16384},
    {"id": "laya", "category": "Decision", "context_length": 8192},
    {"id": "dots-ocr", "category": "OCR", "context_length": 131072},
    {"id": "deepseek-ocr-2", "category": "OCR", "context_length": 8192},
    {"id": "qwen3-asr-1.7b", "category": "ASR", "context_length": 32768},
    {"id": "voxcpm2", "category": "TTS", "context_length": 4096},
]


class _BaseSubClient:
    def __init__(self, parent: "EvrenClient"):
        self._p = parent


class LLMSubClient(_BaseSubClient):
    async def list_models(self) -> List[Dict[str, Any]]:
        if self._p.config.demo_mode:
            return DEMO_MODELS
        data = await self._p._request("GET", "/models")
        return data.get("data", data) if isinstance(data, dict) else data

    async def quota(self) -> Dict[str, Any]:
        if self._p.config.demo_mode:
            return {
                "mode": "demo",
                "daily_limit_tokens": 15_000_000,
                "used_tokens_today": 0,
                "remaining_tokens": 15_000_000,
            }
        return await self._p._request("GET", "/quota")

    async def terms_status(self) -> Dict[str, Any]:
        if self._p.config.demo_mode:
            return {"accepted": True, "mode": "demo"}
        return await self._p._request("GET", "/terms/status")

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        model: str = "deepseek-v4.1-flash",
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> Dict[str, Any]:
        if self._p.config.demo_mode:
            last_user = next(
                (str(m.get("content", "")) for m in reversed(messages) if m.get("role") == "user"),
                "",
            )
            content = (
                "EVREN-Sentinel Demo Analizi (Çevrimdışı):\n"
                f"Sorgu özeti: {last_user[:180]}\n\n"
                "Tespit edilen olaylar ilgili mevzuat ve kalite kontrol maddeleriyle eşleştirilmiştir. "
                "Kritik bulgular için saha amirine anlık bildirim ve düzeltici faaliyet önerilir."
            )
            return {
                "id": "demo-chat-1",
                "model": model,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 64, "total_tokens": 184},
            }
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max(2048, max_tokens),
            "temperature": temperature,
        }
        return await self._p._request("POST", "/chat/completions", json=payload)

    async def respond(self, input_text: str, model: str = "deepseek-v4.1-flash") -> Dict[str, Any]:
        if self._p.config.demo_mode:
            return {"id": "demo-resp-1", "model": model, "output_text": f"[DEMO] {input_text[:140]}"}
        return await self._p._request("POST", "/responses", json={"model": model, "input": input_text})


class MultimodalSubClient(_BaseSubClient):
    async def analyze_image(
        self,
        image_bytes: bytes,
        prompt: str,
        model: str = "qwen3-vl-30b",
        mime_type: str = "image/jpeg",
    ) -> str:
        if self._p.config.demo_mode:
            lower = prompt.lower()
            if "baretsiz" in lower or "baret" in lower or "isg" in lower:
                return (
                    "Görsel bağlam doğrulaması (qwen3-vl-30b demo): Aktif şantiye/üretim sahasında "
                    "kişisel koruyucu donanım (baret) eksikliği doğrulandı. Kişi çalışma alanı "
                    "içerisinde bulunduğundan yanlış alarm değildir; saha uyarısı gereklidir."
                )
            if "yangin" in lower or "duman" in lower or "alev" in lower:
                return (
                    "Görsel bağlam doğrulaması (qwen3-vl-30b demo): Belirgin alev/duman dokusu ve "
                    "termal parlaklık yayılımı gözlemlendi. Acil müdahale ve tahliye protokolü önerilir."
                )
            return (
                "Görsel bağlam doğrulaması (qwen3-vl-30b demo): Baskılı devre kartı (PCB) bakır hatları "
                "üzerinde geometrik süreksizlik/üretim kusuru doğrulandı. Kartın karantina hattına "
                "ayrılması önerilir."
            )

        b64 = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "model": model,
            "max_tokens": 2048,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                    ],
                }
            ],
        }
        res = await self._p._request("POST", "/chat/completions", json=payload)
        return res["choices"][0]["message"]["content"]

    async def ocr(
        self,
        file_bytes: bytes,
        filename: str = "document.png",
        model: str = "dots-ocr",
    ) -> str:
        if self._p.config.demo_mode:
            return f"[DEMO OCR - {model}] {filename} sayfasından çıkarılan örnek metin."
        b64 = base64.b64encode(file_bytes).decode("ascii")
        payload = {"model": model, "image": f"data:application/octet-stream;base64,{b64}"}
        res = await self._p._request("POST", "/ocr", json=payload)
        return res.get("text") or res.get("content") or str(res)


class RAGSubClient(_BaseSubClient):
    async def embed(self, texts: List[str], model: str = "qwen3-embedding-8b") -> List[List[float]]:
        if not texts:
            return []
        if self._p.config.demo_mode:
            return [_deterministic_embedding(t) for t in texts]
        res = await self._p._request("POST", "/embeddings", json={"model": model, "input": texts})
        return [item["embedding"] for item in res["data"]]

    async def rerank(
        self,
        query: str,
        documents: List[str],
        model: str = "qwen3-reranker-8b",
        top_n: int = 5,
    ) -> List[Dict[str, Any]]:
        if not documents:
            return []
        if self._p.config.demo_mode:
            q_terms = {w.strip(".,!?:;").lower() for w in query.split() if len(w) > 2}
            scored = []
            for idx, doc in enumerate(documents):
                d_lower = doc.lower()
                hits = sum(1 for qt in q_terms if qt in d_lower)
                score = round(min(0.99, 0.25 + hits * 0.18), 4)
                scored.append({"index": idx, "relevance_score": score, "document": doc})
            scored.sort(key=lambda x: x["relevance_score"], reverse=True)
            return scored[:top_n]
        res = await self._p._request(
            "POST",
            "/rerank",
            json={"model": model, "query": query, "documents": documents, "top_n": top_n},
        )
        return res.get("results", [])


class DecisionSubClient(_BaseSubClient):
    async def classify(
        self,
        text: str,
        labels: Optional[List[str]] = None,
        model: str = "clef",
    ) -> Dict[str, Any]:
        labels = labels or ["KRITIK", "ORTA", "YANLIS_ALARM"]
        if self._p.config.demo_mode:
            low = text.lower()
            if any(k in low for k in ["yangin", "alev", "baretsiz", "kisa_devre", "acik_devre", "eksik_delik"]):
                verdict = "KRITIK" if "KRITIK" in labels else labels[0]
                conf = 0.94
            elif any(k in low for k in ["duman", "kenar_kirigi", "bakir", "fazla_bakir"]):
                verdict = "ORTA" if "ORTA" in labels else labels[0]
                conf = 0.87
            else:
                verdict = "YANLIS_ALARM" if "YANLIS_ALARM" in labels else labels[-1]
                conf = 0.81
            return {"model": model, "label": verdict, "confidence": conf, "labels": labels}
        payload = {"model": model, "input": text, "labels": labels}
        return await self._p._request("POST", "/systemone", json=payload)

    async def guard(self, text: str, model: str = "qwen3-guard-4b") -> Dict[str, Any]:
        if self._p.config.demo_mode:
            return {"model": model, "safe": True, "flagged": False}
        res = await self._p._request("POST", "/moderations", json={"model": model, "input": text})
        results = res.get("results", [{}])
        flagged = bool(results[0].get("flagged", False)) if results else False
        return {"model": model, "safe": not flagged, "flagged": flagged, "raw": res}


class AudioSubClient(_BaseSubClient):
    async def transcribe(
        self,
        audio_bytes: bytes,
        filename: str = "command.wav",
        model: str = "qwen3-asr-1.7b",
    ) -> str:
        if self._p.config.demo_mode:
            return "Son kritik olayları ve ilgili İSG yönetmelik maddelerini özetle."
        files = {"file": (filename, audio_bytes, "audio/wav")}
        data = {"model": model, "language": "tr"}
        res = await self._p._request("POST", "/audio/transcriptions", files=files, data=data)
        return res.get("text", "")

    async def speak(
        self,
        text: str,
        voice: str = "emre",
        model: str = "voxcpm2",
    ) -> bytes:
        if self._p.config.demo_mode:
            freq = 523.25 if "kritik" in text.lower() or "uyarı" in text.lower() else 440.0
            return _synthesize_wav_48k(duration_sec=0.75, freq_hz=freq)
        return await self._p._request_bytes(
            "POST",
            "/audio/speech",
            json={"model": model, "input": text, "voice": voice, "response_format": "wav"},
        )


class VisionSubClient(_BaseSubClient):
    async def detect(
        self,
        image_bytes: bytes,
        mission: str = "pcb",
        conf_threshold: float = 0.25,
        model_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Run object detection via EVREN Vision API or deterministic local demo detector."""
        if not self._p.config.demo_mode and self._p.config.vision_token and model_id:
            url = f"{self._p.config.platform_url}/api/v1/inference/{model_id}"
            headers = {"Authorization": f"Bearer {self._p.config.vision_token}"}
            files = {"file": ("frame.jpg", image_bytes, "image/jpeg")}
            data = {"conf": str(conf_threshold)}
            self._p._consume_budget()
            async with self._p._new_http_client() as client:
                r = await client.post(url, headers=headers, files=files, data=data)
                if r.status_code >= 400:
                    raise EvrenAPIError(r.status_code, r.text)
                payload = r.json()
                preds = payload.get("predictions", payload.get("detections", []))
                out = []
                for p in preds:
                    tr_key, disp, dom, sev = normalize_label(str(p.get("class", p.get("label", "unknown"))))
                    out.append(
                        {
                            "raw_label": p.get("class", p.get("label")),
                            "tr_label": tr_key,
                            "display_tr": disp,
                            "domain": dom,
                            "severity": sev,
                            "confidence": float(p.get("confidence", p.get("score", 0.5))),
                            "bbox": p.get("bbox", [0.1, 0.1, 0.3, 0.3]),
                        }
                    )
                return out

        # Deterministic realistic detections based on mission + image hash
        h = int(hashlib.md5(image_bytes[:4096]).hexdigest()[:8], 16)
        jitter = ((h % 19) - 9) * 0.004
        if mission == "isg":
            raw_dets = [
                ("no-hardhat", 0.93, [0.14 + jitter, 0.16, 0.34 + jitter, 0.62]),
                ("hardhat", 0.96, [0.56 - jitter, 0.18, 0.78 - jitter, 0.64]),
            ]
        elif mission == "yangin":
            raw_dets = [
                ("fire", 0.91, [0.28 + jitter, 0.42, 0.56 + jitter, 0.80]),
                ("smoke", 0.88, [0.22 - jitter, 0.10, 0.68 - jitter, 0.48]),
            ]
        else:  # pcb
            raw_dets = [
                ("short", 0.95, [0.18 + jitter, 0.24, 0.37 + jitter, 0.44]),
                ("missing_hole", 0.92, [0.58 - jitter, 0.52, 0.74 - jitter, 0.70]),
                ("mouse_bite", 0.86, [0.40 + jitter, 0.15, 0.52 + jitter, 0.30]),
            ]

        out = []
        for raw, conf, box in raw_dets:
            if conf < conf_threshold:
                continue
            tr_key, disp, dom, sev = normalize_label(raw)
            out.append(
                {
                    "raw_label": raw,
                    "tr_label": tr_key,
                    "display_tr": disp,
                    "domain": dom,
                    "severity": sev,
                    "confidence": conf,
                    "bbox": [round(max(0.0, min(1.0, c)), 4) for c in box],
                }
            )
        return out


class EvrenClient:
    """Unified async client for all EVREN National AI Platform services."""

    def __init__(
        self,
        config: Optional[EvrenConfig] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        self.config = config or EvrenConfig.from_env()
        self._transport = transport
        self.api_calls_used = 0

        self.llm = LLMSubClient(self)
        self.multimodal = MultimodalSubClient(self)
        self.rag = RAGSubClient(self)
        self.decision = DecisionSubClient(self)
        self.audio = AudioSubClient(self)
        self.vision = VisionSubClient(self)

    def _new_http_client(self) -> httpx.AsyncClient:
        kwargs: Dict[str, Any] = {"timeout": self.config.timeout_seconds}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.AsyncClient(**kwargs)

    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        if self.config.api_key:
            headers["X-API-Key"] = self.config.api_key
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        return headers

    def _consume_budget(self) -> None:
        if self.api_calls_used >= self.config.max_calls_per_session:
            raise BudgetExceededError(
                f"Session API call budget ({self.config.max_calls_per_session}) exceeded."
            )
        self.api_calls_used += 1

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        self._consume_budget()
        url = f"{self.config.llm_base_url}{path}"
        last_err: Optional[Exception] = None
        for attempt in range(self.config.max_retries + 1):
            try:
                async with self._new_http_client() as client:
                    resp = await client.request(method, url, headers=self._headers(), **kwargs)
                if resp.status_code in {429, 502, 503, 504} and attempt < self.config.max_retries:
                    await asyncio.sleep(0.4 * (2**attempt))
                    continue
                if resp.status_code >= 400:
                    raise EvrenAPIError(resp.status_code, resp.text)
                return resp.json()
            except httpx.HTTPError as exc:
                last_err = exc
                if attempt < self.config.max_retries:
                    await asyncio.sleep(0.4 * (2**attempt))
                    continue
                raise EvrenAPIError(0, str(exc)) from exc
        raise EvrenAPIError(0, str(last_err))

    async def _request_bytes(self, method: str, path: str, **kwargs: Any) -> bytes:
        self._consume_budget()
        url = f"{self.config.llm_base_url}{path}"
        async with self._new_http_client() as client:
            resp = await client.request(method, url, headers=self._headers(), **kwargs)
        if resp.status_code >= 400:
            raise EvrenAPIError(resp.status_code, resp.text)
        return resp.content
