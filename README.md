<p align="center">
  <img src="docs/assets/evren-emblem.svg" width="96" alt="EVREN-Sentinel Emblem" />
</p>

<h1 align="center">EVREN-Sentinel</h1>

<p align="center">
  <strong>Multimodal Turkish Industrial AI Command Center &amp; Open-Source Python SDK for the EVREN National AI Platform</strong>
</p>

<p align="center">
  <a href="README.tr.md">🇹🇷 Türkçe Dokümantasyon</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#evren-h200-model-arena">EVREN H200 Benchmarks</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#evren-sdk--cli">evren-sdk &amp; CLI</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/License-Apache--2.0-blue.svg" alt="License" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg" alt="Python" />
  <img src="https://img.shields.io/badge/React-18%20%2B%20TypeScript-61DAFB.svg" alt="React" />
  <img src="https://img.shields.io/badge/EVREN-National%20AI%20Platform-06B6D4.svg" alt="EVREN" />
</p>

---

**EVREN-Sentinel** unifies the entire [**EVREN Platform (`evren.ssyz.org.tr`)**](https://evren.ssyz.org.tr) ecosystem—**72× NVIDIA H200** computer vision training, **8× RTX A6000** inference, and **14 sovereign LLM / VLM / OCR / ASR / TTS / RAG / Decision / Guard models**—into a single production-grade, two-stage multimodal Command Center and reusable Python SDK (`evren-sdk`).

It includes a **zero-cost Offline Demo Mode (`DEMO_MODE=true`)** out of the box so anyone can run the full UI, object tracking, ROI zone filtering, Stage-2 VLM triage, Hybrid RAG + Shift Audit Report generator, and 48 kHz Turkish Voice Console with **0 CR spent**.

---

## Architecture

Why two-stage multimodal AI? Running a Vision-Language Model on every frame is slow and expensive, while standalone YOLO detectors suffer from false alarms. **EVREN-Sentinel** combines fast Stage-1 detection & tracking with selective Stage-2 reasoning and regulation-grounded RAG:

```mermaid
flowchart LR
    subgraph Input["1. Multimodal Inputs"]
        CAM["Camera / Video / Image"]
        PDF["Regulation & QA PDFs"]
        MIC["Turkish Voice Command"]
    end

    subgraph Stage1["2. Stage-1 Fast Vision & Tracking"]
        VIS["EVREN Vision API / YOLO26\n(PCB · PPE Hard-Hat · Fire & Smoke)"]
        TRK["IoU Object Tracker\n+ ROI Polygon Filter"]
    end

    subgraph Stage2["3. Stage-2 VLM & Decision Triage"]
        VLM["qwen3-vl-30b\n(Visual Root-Cause)"]
        CLEF["clef (/v1/systemone)\n(KRITIK / ORTA / YANLIS_ALARM)"]
        GUARD["qwen3-guard-4b\n(Output Safety Filter)"]
    end

    subgraph RAG["4. Document OCR + Hybrid RAG"]
        OCR["PyMuPDF + dots-ocr\n(Turkish Article Chunking)"]
        EMB["qwen3-embedding-8b\n+ BM25 Hybrid Search"]
        RRK["qwen3-reranker-8b"]
        LLM["deepseek-v4.1-flash (1M ctx)\n(Cited Audit Reports)"]
    end

    subgraph Voice["5. Turkish Voice Loop"]
        ASR["qwen3-asr-1.7b"]
        TTS["voxcpm2 (48 kHz WAV)"]
    end

    CAM --> VIS --> TRK -->|"Alert Trigger"| VLM --> CLEF --> GUARD
    PDF --> OCR --> EMB --> RRK --> LLM
    MIC --> ASR --> LLM --> TTS
```

---

## Command Center Screenshots

| Canlı Komuta (Live Vision + ROI + Turkish Labels) | AI Doğrulama (VLM + Clef + Guard + TTS) |
| :---: | :---: |
| ![Live Monitor](docs/screenshots/01_live_monitor.png) | ![Triage Feed](docs/screenshots/02_triage_feed.png) |

| Mevzuat RAG & Denetim Raporu | Sesli Komuta (ASR + 48 kHz TTS) |
| :---: | :---: |
| ![Audit RAG](docs/screenshots/03_audit_rag.png) | ![Voice Console](docs/screenshots/04_voice_console.png) |

| EVREN H200 Model Arena |
| :---: |
| ![Model Arena](docs/screenshots/05_model_arena.png) |

---

## EVREN H200 Model Arena

Real models trained on **EVREN (`evren.ssyz.org.tr`)** 72× NVIDIA H200 cluster across open-licensed industrial datasets:

| Model | Architecture | Mission | mAP@50 | mAP@50-95 | Precision | Recall | F1 | Duration | Cost |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`pcb-rtdetr-l-v1`** | RT-DETR Large | PCB Defect (6 classes) | **95.4%** | 48.1% | **96.9%** | **93.1%** | **94.9%** | 18 min | 3.2 CR |
| **`pcb-yolo26s-v1`** | YOLO26 Small | PCB Defect (6 classes) | 94.5% | 48.1% | 96.1% | 89.6% | 92.7% | 5 min | 0.9 CR |
| **`hardhat-yolo26n-v1`** | YOLO26 Nano | PPE Hard-Hat (1,974 imgs) | **92.8%** | **54.0%** | 90.6% | 86.6% | 88.5% | 8 min | 1.4 CR |
| **`pcb-yolo11n-baseline`** | YOLO11 Nano | PCB Defect (6 classes) | 89.4% | 45.1% | 91.9% | 83.6% | 87.6% | 4 min | 0.8 CR |
| **`yangin-duman-yolo26n-v1`** | YOLO26 Nano | Fire & Smoke (2,000 TR imgs) | *Training* | — | — | — | — | 100 ep | ~0.27 CR |

### Published EVREN Datasets
- [Endüstriyel PCB Devre Kartı Hata Tespiti (6 Sınıf)](https://evren.ssyz.org.tr/datasets/ubcff5773d933/endustriyel-pcb-devre-karti-hata-tespiti-6-sinif) — 693 images, 2,953 boxes (MIT)
- [İş Güvenliği Baret Tespiti (Hardhat / No-Hardhat)](https://evren.ssyz.org.tr/datasets/ubcff5773d933/is-guvenligi-baret-tespiti-hardhat-no-hardhat) — 1,974 images, 5,518 boxes (CC-BY-4.0)
- [Acil Durum Yangın ve Duman Tespiti (Türkçe)](https://evren.ssyz.org.tr/datasets/ubcff5773d933/acil-durum-yangin-ve-duman-tespiti-turkce) — 2,000 Turkish-labeled images (`yangin`, `duman`), 2,786 boxes (Apache-2.0)

---

## Standard Turkish Vision Taxonomy & Dataset Localizer

`evren_sdk.taxonomy` and `scripts/dataset_tools/tr_localizer.py` standardize open English datasets into clean, EVREN-ready **Turkish-labeled YOLO Detection ZIP archives**:

| Domain | Raw English Label | Canonical Turkish Key | Display Label (TR) | Default Severity |
| :--- | :--- | :--- | :--- | :---: |
| **PCB QA** | `missing_hole` | `eksik_delik` | Eksik Delik | `KRITIK` |
| **PCB QA** | `open_circuit`, `short` | `acik_devre`, `kisa_devre` | Açık Devre / Kısa Devre | `KRITIK` |
| **PCB QA** | `mouse_bite`, `spur`, `spurious_copper` | `kenar_kirigi`, `bakir_cikintisi`, `fazla_bakir` | Kenar Kırığı / Bakır Kusuru | `ORTA` |
| **PPE / İSG** | `hardhat`, `no-hardhat` | `baret`, `baretsiz` | Baretli / Baretsiz Çalışan | `BILGI` / `KRITIK` |
| **Emergency** | `fire`, `smoke` | `yangin`, `duman` | Yangın / Alev, Duman | `KRITIK` / `ORTA` |

```bash
python scripts/dataset_tools/tr_localizer.py \
  --input raw_dataset.zip \
  --output evren_turkish_yolo.zip \
  --map 0=yangin --map 1=duman
```

---

## Quick Start

### Option 1: Docker Compose (Recommended)
```bash
cp .env.example .env
docker compose up --build
```
- **Web UI:** http://localhost:3000
- **API & Swagger Docs:** http://localhost:8000/docs

### Option 2: Local Development
```bash
# 1. Install SDK & Backend
pip install -e packages/evren-sdk
pip install -r backend/requirements.txt

# 2. Run FastAPI Backend (from backend/)
cd backend
uvicorn app.main:app --reload --port 8000

# 3. Run React Frontend (in a second terminal)
cd frontend
npm install
npm run dev
```

> **Live EVREN Mode:** Copy `.env.example` to `.env`, set `EVREN_API_KEY=evren_llm_...` (from `evren.ssyz.org.tr/api-keys`), and set `DEMO_MODE=false`. Never commit `.env`.

---

## `evren-sdk` & CLI

```python
import asyncio
from evren_sdk import EvrenClient, EvrenConfig

async def main():
    client = EvrenClient(EvrenConfig.from_env())
    models = await client.llm.list_models()
    verdict = await client.decision.classify("baretsiz calisan tespit edildi")
    wav_bytes = await client.audio.speak("Kritik uyarı: Baretsiz çalışan tespit edildi.", voice="emre")
    print(len(models), verdict, len(wav_bytes))

asyncio.run(main())
```

```bash
evren-cli --demo status
evren-cli --demo models
evren-cli --demo taxonomy
evren-cli --demo demo-check
```

---

## Running Offline Tests (0 CR)

```bash
pytest packages/evren-sdk/tests scripts/dataset_tools/tests backend/tests -v
cd frontend && npx tsc --noEmit && npm run build
```

## License

Apache-2.0 — Copyright 2026 [Enis Doğan](https://github.com/ensibey).
