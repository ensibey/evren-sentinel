"""SQLAlchemy database models and EVREN H200 benchmark seed data."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    mission = Column(String(32), nullable=False)
    source_name = Column(String(128), nullable=False)
    tr_label = Column(String(64), nullable=False)
    display_tr = Column(String(128), nullable=False)
    confidence = Column(Float, nullable=False)
    track_id = Column(Integer, nullable=False, default=1)
    bbox_json = Column(Text, nullable=False, default="[]")
    in_roi = Column(Boolean, nullable=False, default=True)
    stage2_verdict = Column(String(32), nullable=False, default="BEKLEMEDE")  # KRITIK | ORTA | YANLIS_ALARM | BEKLEMEDE
    stage2_reason = Column(Text, nullable=False, default="")
    stage2_action = Column(Text, nullable=False, default="")
    guard_safe = Column(Boolean, nullable=False, default=True)
    tts_script = Column(Text, nullable=False, default="")
    image_b64_thumb = Column(Text, nullable=False, default="")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(256), nullable=False)
    filename = Column(String(256), nullable=False)
    page_count = Column(Integer, nullable=False, default=1)
    chunk_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=_utcnow, nullable=False)
    chunks = relationship("DocChunk", back_populates="document", cascade="all, delete-orphan")


class DocChunk(Base):
    __tablename__ = "doc_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    page_num = Column(Integer, nullable=False, default=1)
    section_title = Column(String(256), nullable=False, default="Genel")
    content = Column(Text, nullable=False)
    embedding_json = Column(Text, nullable=False)
    document = relationship("Document", back_populates="chunks")


class BenchmarkRun(Base):
    __tablename__ = "benchmark_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_name = Column(String(128), unique=True, nullable=False)
    family = Column(String(64), nullable=False)
    dataset_name = Column(String(256), nullable=False)
    mission = Column(String(32), nullable=False)
    map50 = Column(Float, nullable=False)
    map50_95 = Column(Float, nullable=False)
    precision = Column(Float, nullable=False)
    recall = Column(Float, nullable=False)
    f1 = Column(Float, nullable=False)
    duration_min = Column(Float, nullable=False)
    cost_cr = Column(Float, nullable=False)
    source = Column(String(64), nullable=False, default="EVREN H200 (1 GPU)")
    evren_url = Column(String(512), nullable=False, default="")


SEED_BENCHMARKS: List[dict] = [
    {
        "model_name": "pcb-yolo11n-baseline",
        "family": "YOLO11 Nano",
        "dataset_name": "Endüstriyel PCB Devre Kartı Hata Tespiti (6 Sınıf) v1.0",
        "mission": "pcb",
        "map50": 89.4,
        "map50_95": 45.1,
        "precision": 91.9,
        "recall": 83.6,
        "f1": 87.6,
        "duration_min": 4.0,
        "cost_cr": 0.8,
        "source": "EVREN H200 (1 GPU)",
        "evren_url": "https://evren.ssyz.org.tr/models",
    },
    {
        "model_name": "pcb-yolo26s-v1",
        "family": "YOLO26 Small",
        "dataset_name": "Endüstriyel PCB Devre Kartı Hata Tespiti (6 Sınıf) v1.0",
        "mission": "pcb",
        "map50": 94.5,
        "map50_95": 48.1,
        "precision": 96.1,
        "recall": 89.6,
        "f1": 92.7,
        "duration_min": 5.0,
        "cost_cr": 0.9,
        "source": "EVREN H200 (1 GPU)",
        "evren_url": "https://evren.ssyz.org.tr/models/ubcff5773d933/pcb-yolo26s-v1",
    },
    {
        "model_name": "pcb-rtdetr-l-v1",
        "family": "RT-DETR Large",
        "dataset_name": "Endüstriyel PCB Devre Kartı Hata Tespiti (6 Sınıf) v1.0",
        "mission": "pcb",
        "map50": 95.4,
        "map50_95": 48.1,
        "precision": 96.9,
        "recall": 93.1,
        "f1": 94.9,
        "duration_min": 18.0,
        "cost_cr": 3.2,
        "source": "EVREN H200 (1 GPU)",
        "evren_url": "https://evren.ssyz.org.tr/models",
    },
    {
        "model_name": "hardhat-yolo26n-v1",
        "family": "YOLO26 Nano",
        "dataset_name": "İş Güvenliği Baret Tespiti (1.974 Görsel) v1.0",
        "mission": "isg",
        "map50": 92.8,
        "map50_95": 54.0,
        "precision": 90.6,
        "recall": 86.6,
        "f1": 88.5,
        "duration_min": 8.0,
        "cost_cr": 1.4,
        "source": "EVREN H200 (1 GPU)",
        "evren_url": "https://evren.ssyz.org.tr/models",
    },
]


def init_db(database_url: str) -> sessionmaker:
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args, future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with SessionLocal() as db:
        for row in SEED_BENCHMARKS:
            exists = db.query(BenchmarkRun).filter_by(model_name=row["model_name"]).first()
            if not exists:
                db.add(BenchmarkRun(**row))
        db.commit()
    return SessionLocal
