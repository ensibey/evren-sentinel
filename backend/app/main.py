"""EVREN-Sentinel FastAPI Backend — REST + WebSocket Command Center API."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from evren_sdk import EvrenClient

from .config import BackendSettings
from .demo.assets import SAMPLE_DESCRIPTIONS, SAMPLES_DIR, ensure_regulation_pdf
from .db import BenchmarkRun, Document, Incident, init_db
from .pipelines.rag_engine import generate_audit_report, hybrid_query, ingest_pdf
from .pipelines.tracker import IoUTracker
from .pipelines.triage_agent import triage_incident
from .pipelines.vision_pipeline import run_detection, serialize_incident
from .pipelines.voice_agent import process_voice_command


class ModePayload(BaseModel):
    demo_mode: bool


class RagQueryPayload(BaseModel):
    question: str
    top_k: int = 4


class VoiceTextPayload(BaseModel):
    text: str
    voice: str = "emre"


class BenchmarkPayload(BaseModel):
    model_name: str
    family: str
    dataset_name: str
    mission: str
    map50: float
    map50_95: float
    precision: float
    recall: float
    f1: float
    duration_min: float
    cost_cr: float
    source: str = "EVREN H200 (1 GPU)"
    evren_url: str = ""


class AppState:
    def __init__(self, settings: Optional[BackendSettings] = None):
        self.settings = settings or BackendSettings.load()
        self.SessionLocal = init_db(self.settings.database_url)
        self.client = EvrenClient(self.settings.to_sdk_config())
        self.tracker = IoUTracker()
        self.ws_clients: List[WebSocket] = []


def create_app(settings: Optional[BackendSettings] = None) -> FastAPI:
    state = AppState(settings=settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pdf_path = ensure_regulation_pdf()
        with state.SessionLocal() as db:
            if db.query(Document).count() == 0 and pdf_path.exists():
                await ingest_pdf(
                    db=db,
                    client=state.client,
                    pdf_bytes=pdf_path.read_bytes(),
                    filename=pdf_path.name,
                    title="EVREN-Sentinel Saha İSG, PCB Kalite ve Yangın Yönetmeliği",
                )
        yield

    app = FastAPI(
        title="EVREN-Sentinel API",
        version="0.1.0",
        description="Multimodal Turkish Industrial AI Command Center powered by EVREN",
        lifespan=lifespan,
    )
    app.state.sentinel = state

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_db():
        db = state.SessionLocal()
        try:
            yield db
        finally:
            db.close()

    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "evren-sentinel"}

    @app.get("/api/status")
    def get_status(db: Session = Depends(get_db)):
        return {
            "demo_mode": state.client.config.demo_mode,
            "has_api_key": bool(state.settings.evren_api_key),
            "api_calls_used": state.client.api_calls_used,
            "max_api_calls": state.client.config.max_calls_per_session,
            "incidents_total": db.query(Incident).count(),
            "incidents_critical": db.query(Incident).filter_by(stage2_verdict="KRITIK").count(),
            "documents_total": db.query(Document).count(),
            "benchmarks_total": db.query(BenchmarkRun).count(),
        }

    @app.post("/api/mode")
    def set_mode(payload: ModePayload):
        if not payload.demo_mode and not state.settings.evren_api_key:
            raise HTTPException(
                status_code=400,
                detail="Canlı mod için .env dosyasında EVREN_API_KEY tanımlı olmalıdır.",
            )
        state.client.config.demo_mode = payload.demo_mode
        return {"demo_mode": state.client.config.demo_mode}

    @app.get("/api/samples")
    def list_samples():
        items = []
        for sid, info in SAMPLE_DESCRIPTIONS.items():
            p = SAMPLES_DIR / info["filename"]
            if p.exists():
                items.append({**info, "image_url": f"/api/samples/{sid}/image"})
        return {"samples": items}

    @app.get("/api/samples/{sample_id}/image")
    def get_sample_image(sample_id: str):
        info = SAMPLE_DESCRIPTIONS.get(sample_id)
        if not info:
            raise HTTPException(status_code=404, detail="Örnek bulunamadı")
        p = SAMPLES_DIR / info["filename"]
        if not p.exists():
            raise HTTPException(status_code=404, detail="Örnek görsel dosyası eksik")
        return FileResponse(p, media_type="image/jpeg")

    @app.post("/api/detect")
    async def detect_endpoint(
        mission: str = Form("pcb"),
        conf: float = Form(0.25),
        roi_json: str = Form("[]"),
        sample_id: Optional[str] = Form(None),
        auto_triage: bool = Form(False),
        file: Optional[UploadFile] = File(None),
        db: Session = Depends(get_db),
    ):
        if file is not None:
            image_bytes = await file.read()
            source_name = file.filename or "upload.jpg"
        elif sample_id and sample_id in SAMPLE_DESCRIPTIONS:
            info = SAMPLE_DESCRIPTIONS[sample_id]
            p = SAMPLES_DIR / info["filename"]
            if not p.exists():
                raise HTTPException(status_code=404, detail="Örnek görsel bulunamadı")
            image_bytes = p.read_bytes()
            source_name = info["filename"]
            mission = info["mission"]
        else:
            raise HTTPException(status_code=400, detail="Görsel dosyası veya sample_id gönderilmelidir.")

        try:
            raw_poly = json.loads(roi_json) if roi_json else []
            roi_polygon: List[Tuple[float, float]] = [(float(pt[0]), float(pt[1])) for pt in raw_poly]
        except Exception:
            roi_polygon = []

        result = await run_detection(
            db=db,
            client=state.client,
            tracker=state.tracker,
            image_bytes=image_bytes,
            mission=mission,
            source_name=source_name,
            conf_threshold=conf,
            roi_polygon=roi_polygon,
            sample_id=sample_id,
        )

        if auto_triage and result["incidents_created"]:
            triaged = []
            for inc_dict in result["incidents_created"]:
                triaged.append(await triage_incident(db, state.client, inc_dict["id"]))
            result["incidents_created"] = triaged

        # Broadcast to any connected live monitor WebSocket clients
        for ws in list(state.ws_clients):
            try:
                await ws.send_json({"type": "detection", "payload": result})
            except Exception:
                state.ws_clients.remove(ws)

        return result

    @app.get("/api/incidents")
    def list_incidents(verdict: Optional[str] = None, db: Session = Depends(get_db)):
        q = db.query(Incident).order_by(Incident.id.desc())
        if verdict and verdict != "ALL":
            q = q.filter(Incident.stage2_verdict == verdict)
        return {"incidents": [serialize_incident(i) for i in q.limit(60).all()]}

    @app.post("/api/incidents/{incident_id}/triage")
    async def triage_endpoint(incident_id: int, db: Session = Depends(get_db)):
        try:
            return await triage_incident(db, state.client, incident_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Olay bulunamadı")

    @app.post("/api/incidents/{incident_id}/speak")
    async def speak_incident_endpoint(incident_id: int, voice: str = "emre", db: Session = Depends(get_db)):
        inc = db.query(Incident).filter(Incident.id == incident_id).first()
        if not inc:
            raise HTTPException(status_code=404, detail="Olay bulunamadı")
        text = inc.tts_script or f"Uyarı: {inc.display_tr} tespit edildi."
        wav = await state.client.audio.speak(text, voice=voice, model="voxcpm2")
        return Response(content=wav, media_type="audio/wav")

    @app.get("/api/rag/documents")
    def list_documents(db: Session = Depends(get_db)):
        docs = db.query(Document).order_by(Document.id.desc()).all()
        return {
            "documents": [
                {
                    "id": d.id,
                    "title": d.title,
                    "filename": d.filename,
                    "page_count": d.page_count,
                    "chunk_count": d.chunk_count,
                    "created_at": d.created_at.isoformat() if d.created_at else "",
                }
                for d in docs
            ]
        }

    @app.post("/api/rag/ingest")
    async def ingest_endpoint(
        file: UploadFile = File(...),
        title: Optional[str] = Form(None),
        db: Session = Depends(get_db),
    ):
        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="Boş PDF dosyası")
        return await ingest_pdf(db, state.client, data, file.filename or "dokuman.pdf", title=title)

    @app.post("/api/rag/query")
    async def rag_query_endpoint(payload: RagQueryPayload, db: Session = Depends(get_db)):
        return await hybrid_query(db, state.client, payload.question, top_k=payload.top_k)

    @app.post("/api/rag/report")
    async def rag_report_endpoint(db: Session = Depends(get_db)):
        return await generate_audit_report(db, state.client)

    @app.post("/api/voice/command")
    async def voice_command_endpoint(
        text: Optional[str] = Form(None),
        voice: str = Form("emre"),
        audio: Optional[UploadFile] = File(None),
        db: Session = Depends(get_db),
    ):
        audio_bytes = await audio.read() if audio is not None else None
        return await process_voice_command(db, state.client, audio_bytes=audio_bytes, text_override=text, voice=voice)

    @app.post("/api/voice/text")
    async def voice_text_endpoint(payload: VoiceTextPayload, db: Session = Depends(get_db)):
        return await process_voice_command(db, state.client, text_override=payload.text, voice=payload.voice)

    @app.get("/api/benchmarks")
    def list_benchmarks(db: Session = Depends(get_db)):
        rows = db.query(BenchmarkRun).order_by(BenchmarkRun.map50.desc()).all()
        return {
            "benchmarks": [
                {
                    "id": r.id,
                    "model_name": r.model_name,
                    "family": r.family,
                    "dataset_name": r.dataset_name,
                    "mission": r.mission,
                    "map50": r.map50,
                    "map50_95": r.map50_95,
                    "precision": r.precision,
                    "recall": r.recall,
                    "f1": r.f1,
                    "duration_min": r.duration_min,
                    "cost_cr": r.cost_cr,
                    "source": r.source,
                    "evren_url": r.evren_url,
                }
                for r in rows
            ]
        }

    @app.post("/api/benchmarks")
    def add_benchmark(payload: BenchmarkPayload, db: Session = Depends(get_db)):
        existing = db.query(BenchmarkRun).filter_by(model_name=payload.model_name).first()
        if existing:
            for k, v in payload.model_dump().items():
                setattr(existing, k, v)
            db.commit()
            return {"status": "updated", "model_name": payload.model_name}
        row = BenchmarkRun(**payload.model_dump())
        db.add(row)
        db.commit()
        return {"status": "created", "model_name": payload.model_name}

    @app.websocket("/ws/monitor")
    async def ws_monitor(websocket: WebSocket):
        await websocket.accept()
        state.ws_clients.append(websocket)
        try:
            await websocket.send_json({"type": "connected", "demo_mode": state.client.config.demo_mode})
            while True:
                msg = await websocket.receive_text()
                if msg == "ping":
                    await websocket.send_json({"type": "pong"})
        except WebSocketDisconnect:
            if websocket in state.ws_clients:
                state.ws_clients.remove(websocket)

    # Serve production frontend bundle if built (used in Docker)
    dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    return app


app = create_app()
