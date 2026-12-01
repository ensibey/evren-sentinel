"""Standard Turkish computer-vision class taxonomy for EVREN-Sentinel."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class LabelSpec:
    """Canonical Turkish label metadata."""

    tr_key: str
    display_tr: str
    domain: str
    default_severity: str  # "KRITIK" | "ORTA" | "BILGI"


TR_TAXONOMY: Dict[str, LabelSpec] = {
    # Elektronik / PCB Kalite Kontrol
    "missing_hole": LabelSpec("eksik_delik", "Eksik Delik", "pcb", "KRITIK"),
    "eksik_delik": LabelSpec("eksik_delik", "Eksik Delik", "pcb", "KRITIK"),
    "mouse_bite": LabelSpec("kenar_kirigi", "Kenar Kırığı", "pcb", "ORTA"),
    "kenar_kirigi": LabelSpec("kenar_kirigi", "Kenar Kırığı", "pcb", "ORTA"),
    "open_circuit": LabelSpec("acik_devre", "Açık Devre", "pcb", "KRITIK"),
    "acik_devre": LabelSpec("acik_devre", "Açık Devre", "pcb", "KRITIK"),
    "short": LabelSpec("kisa_devre", "Kısa Devre", "pcb", "KRITIK"),
    "kisa_devre": LabelSpec("kisa_devre", "Kısa Devre", "pcb", "KRITIK"),
    "spur": LabelSpec("bakir_cikintisi", "Bakır Çıkıntısı", "pcb", "ORTA"),
    "bakir_cikintisi": LabelSpec("bakir_cikintisi", "Bakır Çıkıntısı", "pcb", "ORTA"),
    "spurious_copper": LabelSpec("fazla_bakir", "Fazla Bakır", "pcb", "ORTA"),
    "fazla_bakir": LabelSpec("fazla_bakir", "Fazla Bakır", "pcb", "ORTA"),
    # İş Güvenliği (İSG)
    "hardhat": LabelSpec("baret", "Baretli", "isg", "BILGI"),
    "helmet": LabelSpec("baret", "Baretli", "isg", "BILGI"),
    "baret": LabelSpec("baret", "Baretli", "isg", "BILGI"),
    "no-hardhat": LabelSpec("baretsiz", "Baretsiz Çalışan", "isg", "KRITIK"),
    "no_hardhat": LabelSpec("baretsiz", "Baretsiz Çalışan", "isg", "KRITIK"),
    "no-helmet": LabelSpec("baretsiz", "Baretsiz Çalışan", "isg", "KRITIK"),
    "head": LabelSpec("baretsiz", "Baretsiz Çalışan", "isg", "KRITIK"),
    "baretsiz": LabelSpec("baretsiz", "Baretsiz Çalışan", "isg", "KRITIK"),
    # Acil Durum & Yangın
    "fire": LabelSpec("yangin", "Yangın / Alev", "yangin", "KRITIK"),
    "flame": LabelSpec("yangin", "Yangın / Alev", "yangin", "KRITIK"),
    "yangin": LabelSpec("yangin", "Yangın / Alev", "yangin", "KRITIK"),
    "smoke": LabelSpec("duman", "Duman", "yangin", "ORTA"),
    "duman": LabelSpec("duman", "Duman", "yangin", "ORTA"),
    # Saha / İHA
    "vehicle": LabelSpec("arac", "Araç", "saha", "BILGI"),
    "car": LabelSpec("arac", "Araç", "saha", "BILGI"),
    "arac": LabelSpec("arac", "Araç", "saha", "BILGI"),
    "ship": LabelSpec("gemi", "Gemi", "saha", "BILGI"),
    "gemi": LabelSpec("gemi", "Gemi", "saha", "BILGI"),
    "plane": LabelSpec("ucak", "Uçak", "saha", "BILGI"),
    "airplane": LabelSpec("ucak", "Uçak", "saha", "BILGI"),
    "ucak": LabelSpec("ucak", "Uçak", "saha", "BILGI"),
}


def normalize_label(raw: str) -> Tuple[str, str, str, str]:
    """
    Normalize any English or Turkish raw class label into
    `(tr_key, display_tr, domain, default_severity)`.
    """
    key = raw.strip().lower().replace(" ", "_")
    if key in TR_TAXONOMY:
        spec = TR_TAXONOMY[key]
        return spec.tr_key, spec.display_tr, spec.domain, spec.default_severity
    alt = key.replace("-", "_")
    if alt in TR_TAXONOMY:
        spec = TR_TAXONOMY[alt]
        return spec.tr_key, spec.display_tr, spec.domain, spec.default_severity
    clean_disp = raw.strip().replace("_", " ").title() or "Bilinmeyen"
    return alt or "bilinmeyen", clean_disp, "genel", "ORTA"


def list_domain_labels(domain: str) -> list[LabelSpec]:
    """Return unique canonical LabelSpec entries for a domain."""
    seen = set()
    out = []
    for spec in TR_TAXONOMY.values():
        if spec.domain == domain and spec.tr_key not in seen:
            seen.add(spec.tr_key)
            out.append(spec)
    return out
