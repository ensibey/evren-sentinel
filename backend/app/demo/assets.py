"""Demo sample loader and Turkish Industrial Regulation PDF generator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import fitz  # PyMuPDF

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"
REGULATION_PDF_PATH = Path(__file__).resolve().parent / "isg_pcb_yangin_yonetmeligi_tr.pdf"


SAMPLE_DESCRIPTIONS: Dict[str, dict] = {
    "pcb": {
        "id": "pcb",
        "mission": "pcb",
        "title": "PCB Kalite Kontrol — Eksik Delik & Bakır Kusurları",
        "filename": "pcb_ornek.jpg",
    },
    "isg": {
        "id": "isg",
        "mission": "isg",
        "title": "Şantiye İSG — Baretli ve Baretsiz Çalışanlar",
        "filename": "isg_baret_ornek.jpg",
    },
    "yangin": {
        "id": "yangin",
        "mission": "yangin",
        "title": "Endüstriyel Acil Durum — Yangın ve Duman",
        "filename": "yangin_duman_ornek.jpg",
    },
}


def load_samples_meta() -> Dict[str, dict]:
    meta_file = SAMPLES_DIR / "samples_meta.json"
    if meta_file.exists():
        return json.loads(meta_file.read_text(encoding="utf-8"))
    return {}


def ensure_regulation_pdf() -> Path:
    """Create the built-in Turkish İSG, PCB & Fire Regulation PDF if not yet present."""
    if REGULATION_PDF_PATH.exists():
        return REGULATION_PDF_PATH

    REGULATION_PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    pages = [
        (
            "EVREN-SENTINEL SAHA İSG, KALİTE VE ACİL DURUM YÖNETMELİĞİ\n\n"
            "BÖLÜM 1: İŞ SAĞLIĞI VE GÜVENLİĞİ (6331 SAYILI KANUN UYUMU)\n\n"
            "Madde 1 - Kişisel Koruyucu Donanım (Baret) Zorunluluğu:\n"
            "Şantiye, üretim hattı ve ağır bakım sahalarına giren tüm personel TS EN 397 standardına "
            "uygun koruyucu baret takmak zorundadır. Baretsiz çalışan (baretsiz) tespiti KRİTİK ihlal "
            "sayılır; çalışma derhal durdurulur ve saha amirine 30 saniye içinde sesli uyarı iletilir.\n\n"
            "Madde 2 - Yüksekte Çalışma ve Yasak Bölge İhlalleri:\n"
            "Vinç hareket alanı ve yasak ROI bölgelerine izinsiz girişlerde kamera takip kimliği (Track ID) "
            "kaydedilir. Tekrarlayan ihlallerde İSG eğitim tutanağı düzenlenir."
        ),
        (
            "BÖLÜM 2: ELEKTRONİK ÜRETİM VE PCB KALİTE KONTROL (IPC-A-610 SINIF-3)\n\n"
            "Madde 3 - Kritik PCB Hataları (Açık Devre, Kısa Devre, Eksik Delik):\n"
            "Baskılı devre kartı üzerinde kısa devre (kisa_devre), açık devre (acik_devre) veya "
            "eksik delik (eksik_delik) tespit edilmesi durumunda kart otomatik olarak KRİTİK kusur "
            "sınıfına alınır, üretim bandı karantina kutusuna yönlendirilir ve partide örnekleme artırılır.\n\n"
            "Madde 4 - Orta Seviye Bakır Yüzey Kusurları:\n"
            "Kenar kırığı (kenar_kirigi), bakır çıkıntısı (bakir_cikintisi) ve fazla bakır (fazla_bakir) "
            "kusurları ORTA seviye olarak sınıflandırılır. Optik mikroskop doğrulaması sonrasında düzeltici "
            "aşındırma veya ret kararı verilir."
        ),
        (
            "BÖLÜM 3: ENDÜSTRİYEL YANGIN VE DUMAN ACİL EYLEM PROSEDÜRÜ\n\n"
            "Madde 5 - Erken Duman ve Alev Tespiti:\n"
            "Kapalı üretim veya depo alanında duman (duman) algılandığında vardiya sorumlusu uyarılır ve "
            "havalandırma damperleri kontrol edilir. Açık alev/yangın (yangin) tespitinde VLM doğrulamasının "
            "ardından acil durum sireni ve sesli anons sistemi (voxcpm2) otomatik devreye alınır.\n\n"
            "Madde 6 - Olay Kaydı ve Vardiya Denetim Raporu:\n"
            "Tüm onaylanan KRİTİK ve ORTA olaylar tarih, takip numarası, güven skoru ve kök-neden "
            "açıklamasıyla birlikte değişmez olay defterinde en az 5 yıl saklanır."
        ),
    ]

    for idx, text in enumerate(pages, start=1):
        page = doc.new_page(width=595, height=842)
        html_body = "<br/>".join(line if line else "&nbsp;" for line in text.splitlines())
        page.insert_htmlbox(
            (48, 56, 547, 770),
            f"<div style='font-family: sans-serif; font-size: 11pt; line-height: 1.45;'>{html_body}</div>",
        )
        page.insert_htmlbox(
            (48, 790, 547, 825),
            f"<div style='font-family: sans-serif; font-size: 9pt; color: #555;'>Sayfa {idx} / {len(pages)} — EVREN-Sentinel Resmi Referans</div>",
        )

    doc.save(str(REGULATION_PDF_PATH))
    doc.close()
    return REGULATION_PDF_PATH
