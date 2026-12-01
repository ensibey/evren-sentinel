<p align="center">
  <img src="docs/assets/evren-emblem.svg" width="96" alt="EVREN-Sentinel Amblemi" />
</p>

<h1 align="center">EVREN-Sentinel</h1>

<p align="center">
  <strong>EVREN Millî Yapay Zekâ Platformu için Çok-Modlu Türkçe Endüstriyel Komuta Merkezi &amp; Açık Kaynak Python SDK</strong>
</p>

<p align="center">
  <a href="README.md">🇬🇧 English README</a> •
  <a href="#sistem-mimarisi">Sistem Mimarisi</a> •
  <a href="#evren-h200-model-arena">EVREN H200 Modelleri</a> •
  <a href="#hızlı-kurulum">Hızlı Kurulum</a> •
  <a href="#evren-sdk--cli">evren-sdk &amp; CLI</a>
</p>

---

**EVREN-Sentinel**, Türkiye'nin yerli ve millî yapay zekâ altyapısı [**EVREN (`evren.ssyz.org.tr`)**](https://evren.ssyz.org.tr) üzerindeki **72× NVIDIA H200** görüntü eğitimi, **8× RTX A6000** çıkarım ve **14 modelli LLM / VLM / OCR / ASR / TTS / Embedding / Reranker / Karar / Guard API** ekosistemini tek bir gerçek zamanlı komuta merkezinde ve yeniden kullanılabilir `evren-sdk` kütüphanesinde birleştirir.

Varsayılan **`DEMO_MODE=true`** ayarı sayesinde EVREN API anahtarı olmadan ve **0 CR** harcamadan tüm arayüz, nesne takibi, yasak bölge (ROI) poligonu, Aşama-2 VLM doğrulama, Mevzuat Hibrit RAG + Vardiya Denetim Raporu ve 48 kHz Türkçe Sesli Komuta özellikleri yerel olarak çalıştırılabilir.

---

## Sistem Mimarisi

1. **Aşama-1 Hızlı Görüntü & Takip Katmanı:** EVREN Vision / YOLO26 modelleriyle kareleri analiz eder; `IoUTracker` ile nesne kimliği (Track ID) tutar ve çizilebilen **ROI Yasak Bölge Poligonu** dışındaki gürültüyü eler.
2. **Aşama-2 Akıl Yürütme & Yanlış Alarm Eleme:** Tetiklenen olaylarda **`qwen3-vl-30b`** görsel kök-neden analizi yapar, **`clef`** (`/v1/systemone`) olayı `KRITIK / ORTA / YANLIS_ALARM` olarak sınıflandırır, **`qwen3-guard-4b`** çıktıyı denetler.
3. **Mevzuat OCR + Hibrit RAG:** Yüklenen İSG, PCB kalite ve acil durum PDF yönetmelikleri PyMuPDF + **`dots-ocr`** ile ayrıştırılır; **`qwen3-embedding-8b`** + BM25 hibrit araması ve **`qwen3-reranker-8b`** sonrası **`deepseek-v4.1-flash`** ile sayfa/madde atıflı Türkçe yanıt ve Markdown vardiya denetim raporu üretilir.
4. **Türkçe Sesli Komuta & Anons:** Operatör komutları **`qwen3-asr-1.7b`** ile metne çevrilir, canlı olay defteri + RAG sorgulanır ve **`voxcpm2`** (`emre`, `ece`, `deniz`, `kaan`) ile 48 kHz Türkçe sesli yanıt üretilir.

---

## Ekran Görüntüleri

| Canlı Komuta | AI Doğrulama Akışı |
| :---: | :---: |
| ![Canlı Komuta](docs/screenshots/01_live_monitor.png) | ![AI Doğrulama](docs/screenshots/02_triage_feed.png) |

| Mevzuat RAG & Denetim Raporu | Türkçe Sesli Komuta |
| :---: | :---: |
| ![Mevzuat RAG](docs/screenshots/03_audit_rag.png) | ![Sesli Komuta](docs/screenshots/04_voice_console.png) |

---

## EVREN H200 Model Arena

EVREN (`evren.ssyz.org.tr`) üzerindeki **72× NVIDIA H200** kümesinde bizzat eğitilen gerçek modellerin ölçüm sonuçları:

| Model | Mimari | Görev | mAP@50 | mAP@50-95 | Precision | Recall | F1 | Süre | Maliyet |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`pcb-rtdetr-l-v1`** | RT-DETR Large | PCB Hata (6 Sınıf) | **%95,4** | %48,1 | **%96,9** | **%93,1** | **%94,9** | 18 dk | 3,2 CR |
| **`pcb-yolo26s-v1`** | YOLO26 Small | PCB Hata (6 Sınıf) | %94,5 | %48,1 | %96,1 | %89,6 | %92,7 | 5 dk | 0,9 CR |
| **`hardhat-yolo26n-v1`** | YOLO26 Nano | İSG Baret (1.974 Görsel) | **%92,8** | **%54,0** | %90,6 | %86,6 | %88,5 | 8 dk | 1,4 CR |
| **`pcb-yolo11n-baseline`** | YOLO11 Nano | PCB Hata (6 Sınıf) | %89,4 | %45,1 | %91,9 | %83,6 | %87,6 | 4 dk | 0,8 CR |
| **`yangin-duman-yolo26n-v1`** | YOLO26 Nano | Yangın & Duman (2.000 TR) | *Eğitiliyor* | — | — | — | — | 100 ep | ~0,27 CR |

### EVREN Veri Setleri
- [Endüstriyel PCB Devre Kartı Hata Tespiti (6 Sınıf)](https://evren.ssyz.org.tr/datasets/ubcff5773d933/endustriyel-pcb-devre-karti-hata-tespiti-6-sinif) — 693 görsel, 2.953 etiket (MIT)
- [İş Güvenliği Baret Tespiti (Hardhat / No-Hardhat)](https://evren.ssyz.org.tr/datasets/ubcff5773d933/is-guvenligi-baret-tespiti-hardhat-no-hardhat) — 1.974 görsel, 5.518 etiket (CC-BY-4.0)
- [Acil Durum Yangın ve Duman Tespiti (Türkçe)](https://evren.ssyz.org.tr/datasets/ubcff5773d933/acil-durum-yangin-ve-duman-tespiti-turkce) — 2.000 Türkçe etiketli görsel (`yangin`, `duman`), 2.786 kutu (Apache-2.0)

---

## Hızlı Kurulum

```bash
# Docker ile tek komutla başlatma
cp .env.example .env
docker compose up --build
```
- **Komuta Merkezi Arayüzü:** http://localhost:3000
- **FastAPI Dokümantasyonu (Swagger):** http://localhost:8000/docs

### Yerel Geliştirme & Çevrimdışı Testler (0 CR)
```bash
pip install -e packages/evren-sdk
pip install -r backend/requirements.txt
pytest packages/evren-sdk/tests scripts/dataset_tools/tests backend/tests -v

cd frontend
npm install && npx tsc --noEmit && npm run build
```

## Lisans
Apache-2.0 — Telif Hakkı 2026 [Enis Doğan](https://github.com/ensibey).
