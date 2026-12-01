"""Stage-1 computer-vision detection, Turkish normalization, tracking, and ROI filtering."""

from __future__ import annotations

import base64
import io
import json
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image
from sqlalchemy.orm import Session

from evren_sdk import EvrenClient
from evren_sdk.taxonomy import normalize_label

from ..db import Incident
from ..demo.assets import load_samples_meta
from .tracker import IoUTracker, box_in_roi


def _make_thumbnail_b64(image_bytes: bytes, max_side: int = 360) -> str:
    try:
        im = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=78)
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""


async def run_detection(
    db: Session,
    client: EvrenClient,
    tracker: IoUTracker,
    image_bytes: bytes,
    mission: str = "pcb",
    source_name: str = "upload.jpg",
    conf_threshold: float = 0.25,
    roi_polygon: Optional[List[Tuple[float, float]]] = None,
    sample_id: Optional[str] = None,
    model_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Run detection, normalize to Turkish taxonomy, apply tracker & ROI, and persist alerts."""
    samples_meta = load_samples_meta()
    if client.config.demo_mode and sample_id and sample_id in samples_meta:
        raw_boxes = samples_meta[sample_id]["boxes"]
        detections = []
        for idx, b in enumerate(raw_boxes):
            tr_key, disp, dom, sev = normalize_label(b["raw"])
            conf = round(max(0.75, 0.96 - idx * 0.03), 2)
            if conf >= conf_threshold:
                detections.append(
                    {
                        "raw_label": b["raw"],
                        "tr_label": tr_key,
                        "display_tr": disp,
                        "domain": dom,
                        "severity": sev,
                        "confidence": conf,
                        "bbox": b["bbox"],
                    }
                )
    else:
        detections = await client.vision.detect(
            image_bytes=image_bytes,
            mission=mission,
            conf_threshold=conf_threshold,
            model_id=model_id,
        )

    tracked = tracker.update(detections)
    thumb_b64 = _make_thumbnail_b64(image_bytes)
    created_incidents: List[dict] = []

    for det in tracked:
        in_roi = box_in_roi(det["bbox"], roi_polygon or [])
        det["in_roi"] = in_roi

        # Persist alertable events (all inside ROI when not benign "baret"/"arac", or all in PCB/Yangin)
        is_alertable = in_roi and (det["severity"] in {"KRITIK", "ORTA"} or det["tr_label"] != "baret")
        if is_alertable:
            inc = Incident(
                mission=mission,
                source_name=source_name,
                tr_label=det["tr_label"],
                display_tr=det["display_tr"],
                confidence=float(det["confidence"]),
                track_id=int(det["track_id"]),
                bbox_json=json.dumps(det["bbox"]),
                in_roi=in_roi,
                stage2_verdict="BEKLEMEDE",
                stage2_reason="Aşama-2 VLM & Clef doğrulaması bekleniyor.",
                stage2_action="",
                guard_safe=True,
                tts_script=f"Dikkat: {det['display_tr']} tespit edildi. Güven yüzde {int(det['confidence']*100)}.",
                image_b64_thumb=thumb_b64,
            )
            db.add(inc)
            db.flush()
            det["incident_id"] = inc.id
            created_incidents.append(serialize_incident(inc))
    db.commit()

    return {
        "mission": mission,
        "source_name": source_name,
        "demo_mode": client.config.demo_mode,
        "detections": tracked,
        "incidents_created": created_incidents,
    }


def serialize_incident(inc: Incident) -> Dict[str, Any]:
    return {
        "id": inc.id,
        "created_at": inc.created_at.isoformat() if inc.created_at else "",
        "mission": inc.mission,
        "source_name": inc.source_name,
        "tr_label": inc.tr_label,
        "display_tr": inc.display_tr,
        "confidence": inc.confidence,
        "track_id": inc.track_id,
        "bbox": json.loads(inc.bbox_json or "[]"),
        "in_roi": inc.in_roi,
        "stage2_verdict": inc.stage2_verdict,
        "stage2_reason": inc.stage2_reason,
        "stage2_action": inc.stage2_action,
        "guard_safe": inc.guard_safe,
        "tts_script": inc.tts_script,
        "image_b64_thumb": inc.image_b64_thumb,
    }
