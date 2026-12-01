import { useEffect, useState } from "react";
import { CheckCircle2, RefreshCw, ShieldCheck, Sparkles, Volume2 } from "lucide-react";
import { api } from "../api";
import type { Incident } from "../types";

interface Props {
  refreshSignal: number;
  onActivity: () => void;
}

export function TriageFeed({ refreshSignal, onActivity }: Props) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [filter, setFilter] = useState<string>("ALL");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [speakingId, setSpeakingId] = useState<number | null>(null);

  const load = async () => {
    const res = await api.getIncidents(filter);
    setIncidents(res.incidents);
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter, refreshSignal]);

  const handleTriage = async (id: number) => {
    setBusyId(id);
    try {
      await api.triageIncident(id);
      await load();
      onActivity();
    } finally {
      setBusyId(null);
    }
  };

  const handleSpeak = async (id: number) => {
    setSpeakingId(id);
    try {
      const blob = await api.speakIncident(id, "emre");
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => URL.revokeObjectURL(url);
      await audio.play();
    } finally {
      setSpeakingId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4">
        <div>
          <h2 className="text-base font-semibold text-white">
            Aşama-2 Akıl Yürütme Akışı (qwen3-vl-30b + clef + qwen3-guard-4b)
          </h2>
          <p className="text-xs text-slate-400">
            YOLO tespitleri görsel bağlam ve karar modeliyle doğrulanır; yanlış alarmlar elenir.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: "ALL", label: "Tümü" },
            { id: "KRITIK", label: "Kritik" },
            { id: "ORTA", label: "Orta" },
            { id: "YANLIS_ALARM", label: "Yanlış Alarm" },
          ].map((f) => (
            <button
              key={f.id}
              onClick={() => setFilter(f.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                filter === f.id
                  ? "bg-blue-600 border-blue-400 text-white"
                  : "bg-[#111C33] border-[#1E2D4A] text-slate-300 hover:text-white"
              }`}
            >
              {f.label}
            </button>
          ))}
          <button
            onClick={() => load()}
            className="p-2 rounded-lg bg-[#111C33] border border-[#1E2D4A] text-slate-300 hover:text-white"
            title="Yenile"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {incidents.map((inc) => (
          <div
            key={inc.id}
            className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4 flex gap-4"
          >
            {inc.image_b64_thumb && (
              <img
                src={`data:image/jpeg;base64,${inc.image_b64_thumb}`}
                alt={inc.display_tr}
                className="w-28 h-28 object-cover rounded-xl border border-[#1E2D4A] flex-shrink-0"
              />
            )}
            <div className="flex-1 min-w-0 space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-white">
                    #{inc.id} {inc.display_tr}
                    <span className="ml-2 text-xs font-mono text-cyan-400">
                      Takip #{inc.track_id}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400">
                    Görev: {inc.mission.toUpperCase()} • Güven: %{Math.round(inc.confidence * 100)}
                  </div>
                </div>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                    inc.stage2_verdict === "KRITIK"
                      ? "bg-red-500/20 text-red-300 border border-red-500/30"
                      : inc.stage2_verdict === "ORTA"
                        ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                        : inc.stage2_verdict === "YANLIS_ALARM"
                          ? "bg-slate-600/30 text-slate-300"
                          : "bg-blue-500/20 text-blue-300"
                  }`}
                >
                  {inc.stage2_verdict}
                </span>
              </div>

              <p className="text-xs text-slate-300 leading-relaxed">{inc.stage2_reason}</p>
              {inc.stage2_action && (
                <div className="text-[11px] text-cyan-300 flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 flex-shrink-0" />
                  <span>{inc.stage2_action}</span>
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <button
                  onClick={() => handleTriage(inc.id)}
                  disabled={busyId === inc.id}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 border border-blue-500/40 text-xs text-blue-200 transition"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  {busyId === inc.id ? "Doğrulanıyor..." : "VLM + Clef Yeniden Doğrula"}
                </button>
                <button
                  onClick={() => handleSpeak(inc.id)}
                  disabled={speakingId === inc.id}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/40 text-xs text-cyan-200 transition"
                >
                  <Volume2 className="w-3.5 h-3.5" />
                  {speakingId === inc.id ? "Çalıyor..." : "Sesli Anons (voxcpm2)"}
                </button>
                {inc.guard_safe && (
                  <span className="inline-flex items-center gap-1 text-[11px] text-emerald-400 ml-auto">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    Guard OK
                  </span>
                )}
              </div>
            </div>
          </div>
        ))}
        {incidents.length === 0 && (
          <div className="col-span-full bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-8 text-center text-sm text-slate-400">
            Henüz olay kaydı bulunmuyor. Canlı Komuta sekmesinden bir sahne analiz edin.
          </div>
        )}
      </div>
    </div>
  );
}
