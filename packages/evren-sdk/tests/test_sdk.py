"""Offline unit tests for evren-sdk (0 network calls, 0 CR spent)."""

from __future__ import annotations

import asyncio
import io
import json
import wave

import httpx
import pytest

from evren_sdk import (
    BudgetExceededError,
    EvrenClient,
    EvrenConfig,
    normalize_label,
)
from evren_sdk.cli import main as cli_main


def test_turkish_taxonomy_mapping():
    assert normalize_label("missing_hole") == ("eksik_delik", "Eksik Delik", "pcb", "KRITIK")
    assert normalize_label("no-hardhat") == ("baretsiz", "Baretsiz Çalışan", "isg", "KRITIK")
    assert normalize_label("fire") == ("yangin", "Yangın / Alev", "yangin", "KRITIK")
    assert normalize_label("smoke") == ("duman", "Duman", "yangin", "ORTA")
    assert normalize_label("eksik_delik") == ("eksik_delik", "Eksik Delik", "pcb", "KRITIK")


def test_demo_mode_full_pipeline():
    async def _run():
        client = EvrenClient(EvrenConfig(demo_mode=True))
        models = await client.llm.list_models()
        assert len(models) == 14

        chat = await client.llm.chat([{"role": "user", "content": "Baret ihlali özeti"}])
        assert "EVREN-Sentinel" in chat["choices"][0]["message"]["content"]

        embs = await client.rag.embed(["baret zorunluluğu", "pcb kısa devre"])
        assert len(embs) == 2
        assert abs(sum(v * v for v in embs[0]) - 1.0) < 1e-4

        reranked = await client.rag.rerank("baret zorunluluğu", ["madde 1 baret", "pcb lehimi"])
        assert reranked[0]["index"] == 0

        verdict = await client.decision.classify("baretsiz calisan ihlali")
        assert verdict["label"] == "KRITIK"

        wav_bytes = await client.audio.speak("Kritik uyarı")
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            assert wf.getframerate() == 48000
            assert wf.getnchannels() == 1
            assert wf.getnframes() > 1000

        dets = await client.vision.detect(b"sample-image-bytes", mission="isg")
        assert any(d["tr_label"] == "baretsiz" for d in dets)
        assert client.api_calls_used == 0

    asyncio.run(_run())


def test_live_http_serialization_and_budget_guard():
    seen_requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.method, str(request.url), dict(request.headers)))
        if request.url.path.endswith("/chat/completions"):
            body = json.loads(request.content.decode())
            assert body["max_tokens"] >= 2048
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "Canlı test yanıtı"}}]},
            )
        if request.url.path.endswith("/systemone"):
            return httpx.Response(200, json={"label": "KRITIK", "confidence": 0.99})
        return httpx.Response(200, json={"ok": True})

    async def _run():
        cfg = EvrenConfig(api_key="evren_llm_test_key", demo_mode=False, max_calls_per_session=2)
        client = EvrenClient(cfg, transport=httpx.MockTransport(handler))

        res = await client.llm.chat([{"role": "user", "content": "Merhaba"}], max_tokens=512)
        assert res["choices"][0]["message"]["content"] == "Canlı test yanıtı"
        assert seen_requests[0][2]["x-api-key"] == "evren_llm_test_key"

        v = await client.decision.classify("test")
        assert v["label"] == "KRITIK"

        with pytest.raises(BudgetExceededError):
            await client.llm.chat([{"role": "user", "content": "Üçüncü çağrı engellenmeli"}])

    asyncio.run(_run())


def test_cli_demo_commands(capsys):
    assert cli_main(["--demo", "taxonomy"]) == 0
    assert cli_main(["--demo", "demo-check"]) == 0
    out = capsys.readouterr().out
    assert "embedding_dims" in out
