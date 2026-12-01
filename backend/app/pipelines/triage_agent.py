"""Stage-2 multimodal triage using qwen3-vl-30b, clef (/v1/systemone), and qwen3-guard-4b."""

from __future__ import annotations

import base64
from typing import Any, Dict

from sqlalchemy.orm import Session

from evren_sdk import EvrenClient

from ..db import Incident
from .vision_pipeline import serialize_incident


async def triage_incident(
    db: Session,
    client: EvrenClient,
    incident_id: int,
) -> Dict[str, Any]:
    """Run VLM visual verification + Clef risk classification + Guard safety check on an Incident."""
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise KeyError(f"Incident {incident_id} not found")

    img_bytes = base64.b64decode(inc.image_b64_thumb) if inc.image_b64_thumb else b""
    vlm_prompt = (
        f"Görev alanı: {inc.mission}. Aşama-1 tespit sınıfı: {inc.display_tr} ({inc.tr_label}), "
        f"güven={inc.confidence:.2f}, ROI içi={inc.in_roi}. "
        "Bu görselde gerçek bir ihlal/kusur olup olmadığını ve teknik kök nedenini 2 kısa Türkçe cümleyle açıkla."
    )
    vlm_reason = await client.multimodal.analyze_image(img_bytes, vlm_prompt, model="qwen3-vl-30b")

    clef_res = await client.decision.classify(
        text=f"{inc.tr_label} {inc.display_tr} {vlm_reason}",
        labels=["KRITIK", "ORTA", "YANLIS_ALARM"],
        model="clef",
    )
    verdict = str(clef_res.get("label", "ORTA"))

    guard_res = await client.decision.guard(vlm_reason, model="qwen3-guard-4b")
    safe = bool(guard_res.get("safe", True))
    if not safe:
        vlm_reason = "Güvenlik filtresi nedeniyle çıktı standart denetim özetine indirgendi."

    if verdict == "KRITIK":
        action = "İlgili hat/bölge için derhal durdurma ve saha amiri bilgilendirmesi."
        tts_script = f"Kritik uyarı! {inc.display_tr} doğrulandı. Acil müdahale gerekiyor."
    elif verdict == "ORTA":
        action = "Vardiya kontrol listesine ekle ve operatör doğrulaması yap."
        tts_script = f"Orta seviye uyarı. {inc.display_tr} tespit edildi, kontrol önerilir."
    else:
        action = "Yanlış alarm olarak kapatıldı."
        tts_script = f"Bilgi: {inc.display_tr} kaydı yanlış alarm olarak elendi."

    inc.stage2_verdict = verdict
    inc.stage2_reason = vlm_reason
    inc.stage2_action = action
    inc.guard_safe = safe
    inc.tts_script = tts_script
    db.commit()
    db.refresh(inc)
    return serialize_incident(inc)
