import { useEffect, useRef, useState } from "react";
import { Crosshair, Play, RotateCcw, ShieldAlert, Sparkles, Upload } from "lucide-react";
import { api } from "../api";
import type { Detection, Mission, SampleScene } from "../types";

interface Props {
  onActivity: () => void;
}

const MISSIONS: { id: Mission; label: string; desc: string }[] = [
  { id: "pcb", label: "PCB Kalite Kontrol", desc: "6 sınıf elektronik kusur tespiti (YOLO26s)" },
  { id: "isg", label: "İSG Baret Denetimi", desc: "Baretli / Baretsiz çalışan tespiti (YOLO26n)" },
  { id: "yangin", label: "Yangın & Duman", desc: "Acil durum erken alev/duman tespiti" },
];

export function LiveMonitor({ onActivity }: Props) {
  const [mission, setMission] = useState<Mission>("pcb");
  const [samples, setSamples] = useState<SampleScene[]>([]);
  const [selectedSample, setSelectedSample] = useState<string>("pcb");
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string>("/api/samples/pcb/image");
  const [conf, setConf] = useState<number>(0.25);
  const [autoTriage, setAutoTriage] = useState<boolean>(true);
  const [roiMode, setRoiMode] = useState<boolean>(false);
  const [roiPoints, setRoiPoints] = useState<[number, number][]>([]);
  const [detections, setDetections] = useState<Detection[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string>("");

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imgRef = useRef<HTMLImageElement | null>(null);

  useEffect(() => {
    api.getSamples().then((res) => setSamples(res.samples)).catch(() => {});
  }, []);

  // Auto-run initial sample on mount so the Command Center looks alive immediately
  useEffect(() => {
    void runAnalysis("pcb", null, "pcb", []);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const drawOverlay = () => {
    const canvas = canvasRef.current;
    const img = imgRef.current;
    if (!canvas || !img || !img.complete || img.naturalWidth === 0) return;
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

    // Draw ROI Polygon if any
    if (roiPoints.length >= 2) {
      ctx.save();
      ctx.beginPath();
      roiPoints.forEach(([nx, ny], idx) => {
        const px = nx * canvas.width;
        const py = ny * canvas.height;
        if (idx === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      });
      if (roiPoints.length >= 3) ctx.closePath();
      ctx.strokeStyle = "#22D3EE";
      ctx.lineWidth = Math.max(2, canvas.width * 0.003);
      ctx.setLineDash([8, 6]);
      ctx.stroke();
      if (roiPoints.length >= 3) {
        ctx.fillStyle = "rgba(34, 211, 238, 0.10)";
        ctx.fill();
      }
      ctx.restore();
    }

    // Draw Detection Bounding Boxes
    const lw = Math.max(2, canvas.width * 0.0035);
    const fontSize = Math.max(13, Math.round(canvas.width * 0.018));
    ctx.font = `600 ${fontSize}px Inter, system-ui, sans-serif`;

    for (const det of detections) {
      const [x1n, y1n, x2n, y2n] = det.bbox;
      const x1 = x1n * canvas.width;
      const y1 = y1n * canvas.height;
      const w = (x2n - x1n) * canvas.width;
      const h = (y2n - y1n) * canvas.height;

      const color =
        !det.in_roi
          ? "#64748B"
          : det.severity === "KRITIK"
            ? "#EF4444"
            : det.severity === "ORTA"
              ? "#F59E0B"
              : "#10B981";

      ctx.strokeStyle = color;
      ctx.lineWidth = lw;
      ctx.strokeRect(x1, y1, w, h);

      const label = `#${det.track_id} ${det.display_tr} %${Math.round(det.confidence * 100)}`;
      const padX = 8;
      const textW = ctx.measureText(label).width + padX * 2;
      const tagH = fontSize + 10;
      const tagX = Math.max(0, Math.min(x1, canvas.width - textW));
      const tagY = Math.max(0, y1 - tagH);

      ctx.fillStyle = color;
      ctx.fillRect(tagX, tagY, textW, tagH);
      ctx.fillStyle = "#FFFFFF";
      ctx.fillText(label, tagX + padX, tagY + fontSize + 1);
    }
  };

  useEffect(() => {
    drawOverlay();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [detections, roiPoints, previewUrl]);

  const handleSelectSample = (sample: SampleScene) => {
    setUploadedFile(null);
    setMission(sample.mission);
    setSelectedSample(sample.id);
    setPreviewUrl(sample.image_url);
    setDetections([]);
    void runAnalysis(sample.mission, null, sample.id, roiPoints);
  };

  const handleFileChange = (file: File | undefined) => {
    if (!file) return;
    setUploadedFile(file);
    setSelectedSample("");
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    setDetections([]);
  };

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!roiMode || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
    setRoiPoints((prev) => [...prev, [Number(nx.toFixed(4)), Number(ny.toFixed(4))]]);
  };

  const runAnalysis = async (
    m: Mission = mission,
    file: File | null = uploadedFile,
    sampleId: string = selectedSample,
    roi: [number, number][] = roiPoints
  ) => {
    setLoading(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("mission", m);
      fd.append("conf", String(conf));
      fd.append("auto_triage", String(autoTriage));
      fd.append("roi_json", JSON.stringify(roi));
      if (file) fd.append("file", file);
      else if (sampleId) fd.append("sample_id", sampleId);

      const res = await api.detect(fd);
      setDetections(res.detections);
      onActivity();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Tespit başarısız");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Left Controls */}
      <div className="lg:col-span-4 space-y-4">
        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4 space-y-4">
          <div>
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300 mb-2">
              1. Görev Modülü Seçimi
            </h2>
            <div className="space-y-2">
              {MISSIONS.map((m) => (
                <button
                  key={m.id}
                  onClick={() => {
                    setMission(m.id);
                    const match = samples.find((s) => s.mission === m.id);
                    if (match && !uploadedFile) handleSelectSample(match);
                  }}
                  className={`w-full text-left p-3 rounded-xl border transition ${
                    mission === m.id
                      ? "bg-blue-600/20 border-cyan-400/60 text-white"
                      : "bg-[#111C33] border-[#1E2D4A] text-slate-300 hover:border-slate-500"
                  }`}
                >
                  <div className="text-sm font-semibold">{m.label}</div>
                  <div className="text-xs text-slate-400 mt-0.5">{m.desc}</div>
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="flex justify-between text-xs text-slate-300 mb-1">
              <span>Güven Eşiği</span>
              <span className="font-mono text-cyan-400">%{Math.round(conf * 100)}</span>
            </div>
            <input
              type="range"
              min={0.1}
              max={0.95}
              step={0.05}
              value={conf}
              onChange={(e) => setConf(parseFloat(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>

          <label className="flex items-center justify-between text-xs text-slate-300 bg-[#111C33] p-3 rounded-xl border border-[#1E2D4A] cursor-pointer">
            <span className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-cyan-400" />
              Otomatik Aşama-2 (VLM + Clef)
            </span>
            <input
              type="checkbox"
              checked={autoTriage}
              onChange={(e) => setAutoTriage(e.target.checked)}
              className="accent-cyan-400 w-4 h-4"
            />
          </label>

          {/* ROI Polygon Tool */}
          <div className="bg-[#111C33] p-3 rounded-xl border border-[#1E2D4A] space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-200 flex items-center gap-1.5">
                <Crosshair className="w-4 h-4 text-cyan-400" />
                Yasak Bölge (ROI Poligonu)
              </span>
              <span className="text-[11px] text-slate-400">{roiPoints.length} nokta</span>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => setRoiMode(!roiMode)}
                className={`flex-1 py-1.5 px-2.5 rounded-lg text-xs font-medium border transition ${
                  roiMode
                    ? "bg-cyan-500/20 border-cyan-400 text-cyan-300"
                    : "bg-[#0D1526] border-[#1E2D4A] text-slate-300 hover:text-white"
                }`}
              >
                {roiMode ? "Çizim Aktif (Tıkla)" : "Bölge Çiz"}
              </button>
              <button
                onClick={() => setRoiPoints([])}
                className="py-1.5 px-2.5 rounded-lg text-xs border border-[#1E2D4A] text-slate-400 hover:text-white"
                title="ROI Temizle"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          <div className="flex gap-2">
            <label className="flex-1 flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl bg-[#111C33] border border-[#1E2D4A] hover:border-cyan-400/50 text-xs font-medium cursor-pointer transition">
              <Upload className="w-4 h-4 text-cyan-400" />
              Görsel Yükle
              <input
                type="file"
                accept="image/*"
                className="hidden"
                onChange={(e) => handleFileChange(e.target.files?.[0])}
              />
            </label>
            <button
              onClick={() => runAnalysis()}
              disabled={loading}
              className="flex-1 flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-xs font-semibold text-white transition"
            >
              <Play className="w-4 h-4" />
              {loading ? "Analiz..." : "Analiz Et"}
            </button>
          </div>
          {error && <div className="text-xs text-red-400 bg-red-950/40 p-2 rounded-lg">{error}</div>}
        </div>

        {/* Detections List */}
        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
            Türkçe Tespit Sonuçları ({detections.length})
          </h3>
          <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
            {detections.map((d, i) => (
              <div
                key={`${d.track_id}-${i}`}
                className="flex items-center justify-between bg-[#111C33] border border-[#1E2D4A] rounded-xl px-3 py-2 text-xs"
              >
                <div>
                  <span className="font-mono text-cyan-400 mr-2">#{d.track_id}</span>
                  <span className="font-semibold text-white">{d.display_tr}</span>
                  <span className="text-slate-400 ml-1.5">({d.tr_label})</span>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      d.severity === "KRITIK"
                        ? "bg-red-500/20 text-red-300"
                        : d.severity === "ORTA"
                          ? "bg-amber-500/20 text-amber-300"
                          : "bg-emerald-500/20 text-emerald-300"
                    }`}
                  >
                    %{Math.round(d.confidence * 100)}
                  </span>
                </div>
              </div>
            ))}
            {detections.length === 0 && (
              <div className="text-xs text-slate-500 py-4 text-center">
                Örnek sahne seçin veya görsel yükleyip Analiz Et&apos;e basın.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Right Stage Canvas */}
      <div className="lg:col-span-8 space-y-4">
        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-cyan-400" />
              <span className="text-sm font-semibold text-slate-200">
                Aşama-1 Görüntü &amp; Takip Sahnesi
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              {samples.map((s) => (
                <button
                  key={s.id}
                  onClick={() => handleSelectSample(s)}
                  className={`px-2.5 py-1 rounded-lg text-xs border transition ${
                    selectedSample === s.id
                      ? "bg-cyan-500/20 border-cyan-400 text-cyan-300"
                      : "bg-[#111C33] border-[#1E2D4A] text-slate-300 hover:border-slate-500"
                  }`}
                >
                  Örnek: {s.mission.toUpperCase()}
                </button>
              ))}
            </div>
          </div>

          <div className="relative rounded-xl overflow-hidden bg-[#060B18] border border-[#1E2D4A] flex items-center justify-center min-h-[380px]">
            <img
              ref={imgRef}
              src={previewUrl}
              alt="EVREN Analiz Sahnesi"
              onLoad={drawOverlay}
              className="hidden"
            />
            <canvas
              ref={canvasRef}
              onClick={handleCanvasClick}
              className={`max-w-full max-h-[520px] w-auto h-auto ${roiMode ? "cursor-crosshair" : "cursor-default"}`}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
