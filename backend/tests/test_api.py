"""End-to-end offline tests for EVREN-Sentinel FastAPI backend."""

from __future__ import annotations

import io
import json
import sys
import wave
from pathlib import Path

import fitz
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import BackendSettings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.pipelines.tracker import IoUTracker, box_in_roi  # noqa: E402


def _make_test_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "test_sentinel.db"
    settings = BackendSettings(
        database_url=f"sqlite:///{db_file}",
        demo_mode=True,
        evren_api_key="",
        evren_vision_token="",
        evren_llm_base_url="https://evren-llmapi.ssyz.org.tr/v1",
        evren_platform_url="https://evren.ssyz.org.tr",
        max_api_calls_per_session=10,
        data_dir=Path(__file__).resolve().parents[1] / "app" / "demo",
    )
    app = create_app(settings=settings)
    return TestClient(app)


def test_tracker_and_roi_polygon():
    tracker = IoUTracker(iou_threshold=0.3)
    f1 = tracker.update([{"tr_label": "baretsiz", "bbox": [0.1, 0.1, 0.3, 0.3]}])
    f2 = tracker.update([{"tr_label": "baretsiz", "bbox": [0.11, 0.11, 0.31, 0.31]}])
    assert f1[0]["track_id"] == f2[0]["track_id"]

    poly = [(0.0, 0.0), (0.5, 0.0), (0.5, 0.5), (0.0, 0.5)]
    assert box_in_roi([0.1, 0.1, 0.3, 0.3], poly) is True
    assert box_in_roi([0.7, 0.7, 0.9, 0.9], poly) is False


def test_full_backend_workflow(tmp_path: Path):
    with _make_test_client(tmp_path) as client:
        # 1. Health & Status & Samples & Benchmarks
        assert client.get("/api/health").json()["status"] == "ok"
        st = client.get("/api/status").json()
        assert st["demo_mode"] is True
        assert st["documents_total"] >= 1
        assert st["benchmarks_total"] >= 3

        samples = client.get("/api/samples").json()["samples"]
        assert len(samples) == 3

        # 2. Sample Detection + Auto-Triage + Speech
        det_res = client.post(
            "/api/detect",
            data={"sample_id": "isg", "conf": "0.25", "auto_triage": "true"},
        )
        assert det_res.status_code == 200
        payload = det_res.json()
        assert any(d["tr_label"] == "baretsiz" for d in payload["detections"])
        assert len(payload["incidents_created"]) >= 1
        inc = payload["incidents_created"][0]
        assert inc["stage2_verdict"] in {"KRITIK", "ORTA", "YANLIS_ALARM"}

        wav_resp = client.post(f"/api/incidents/{inc['id']}/speak")
        assert wav_resp.status_code == 200
        with wave.open(io.BytesIO(wav_resp.content), "rb") as wf:
            assert wf.getframerate() == 48000

        # 3. Hybrid RAG Query + Custom PDF Ingestion + Shift Audit Report
        rag_q = client.post("/api/rag/query", json={"question": "Şantiyede baret zorunlu mu?"}).json()
        assert len(rag_q["citations"]) >= 1
        assert "baret" in rag_q["answer"].lower()

        doc = fitz.open()
        p = doc.new_page()
        p.insert_text((40, 50), "Madde 99 - Özel Test Kuralı: Lazer kaynak alanında koruyucu gözlük şarttır.")
        pdf_bytes = doc.tobytes()
        doc.close()
        ing = client.post(
            "/api/rag/ingest",
            files={"file": ("ozel_kural.pdf", pdf_bytes, "application/pdf")},
            data={"title": "Özel Test Yönetmeliği"},
        )
        assert ing.status_code == 200
        assert ing.json()["chunk_count"] >= 1

        rep = client.post("/api/rag/report").json()
        assert "EVREN-Sentinel Vardiya Denetim" in rep["markdown"]
        assert rep["summary"]["total"] >= 1

        # 4. Voice Command (text & audio)
        v_txt = client.post("/api/voice/text", json={"text": "Kritik olayları özetle", "voice": "emre"}).json()
        assert "audio_base64" in v_txt
        assert len(v_txt["audio_base64"]) > 100

        # 5. Live WebSocket ping
        with client.websocket_connect("/ws/monitor") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "connected"
            ws.send_text("ping")
            assert ws.receive_json()["type"] == "pong"
