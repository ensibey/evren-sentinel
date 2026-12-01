import { useEffect, useState } from "react";
import { Award, Cpu, ExternalLink, TrendingUp } from "lucide-react";
import { api } from "../api";
import type { BenchmarkRun } from "../types";

export function ModelArena() {
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);

  useEffect(() => {
    api.getBenchmarks().then((res) => setRuns(res.benchmarks)).catch(() => {});
  }, []);

  const topMap = runs.length > 0 ? Math.max(...runs.map((r) => r.map50)) : 0;

  return (
    <div className="space-y-5">
      <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Award className="w-5 h-5 text-cyan-400" />
            EVREN H200 Model Arena — Gerçek Eğitim Kıyaslamaları
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            evren.ssyz.org.tr 72× NVIDIA H200 kümesinde eğitilen modellerin gerçek doğruluk, süre ve CR maliyet metrikleri.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="bg-[#111C33] border border-[#1E2D4A] rounded-xl px-4 py-2 text-right">
            <div className="text-[11px] text-slate-400">En Yüksek mAP@50</div>
            <div className="text-lg font-bold text-cyan-400">%{topMap.toFixed(1)}</div>
          </div>
          <div className="bg-[#111C33] border border-[#1E2D4A] rounded-xl px-4 py-2 text-right">
            <div className="text-[11px] text-slate-400">Eğitilen Model</div>
            <div className="text-lg font-bold text-white">{runs.length}</div>
          </div>
        </div>
      </div>

      {/* Bar Comparison Visual */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-5 space-y-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-cyan-400" />
            mAP@50 ve F1 Performans Karşılaştırması
          </div>
          <div className="space-y-4">
            {runs.map((r) => (
              <div key={r.model_name} className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold text-white">
                    {r.model_name} <span className="text-slate-400 font-normal">({r.family})</span>
                  </span>
                  <span className="font-mono text-cyan-300">
                    mAP@50 %{r.map50} • F1 %{r.f1}
                  </span>
                </div>
                <div className="h-2.5 bg-[#111C33] rounded-full overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-blue-600 to-cyan-400 rounded-full"
                    style={{ width: `${Math.min(100, r.map50)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-5 space-y-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
            <Cpu className="w-4 h-4 text-cyan-400" />
            Precision / Recall &amp; Maliyet Verimliliği
          </div>
          <div className="grid grid-cols-1 gap-3">
            {runs.map((r) => (
              <div
                key={r.model_name}
                className="bg-[#111C33] border border-[#1E2D4A] rounded-xl p-3 flex items-center justify-between text-xs"
              >
                <div>
                  <div className="font-semibold text-white">{r.model_name}</div>
                  <div className="text-slate-400 mt-0.5">{r.dataset_name}</div>
                </div>
                <div className="text-right font-mono">
                  <div className="text-emerald-400">
                    P %{r.precision} / R %{r.recall}
                  </div>
                  <div className="text-slate-400 mt-0.5">
                    {r.duration_min} dk • {r.cost_cr} CR
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Detailed Table */}
      <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#111C33] text-slate-300 uppercase tracking-wider text-[11px]">
              <tr>
                <th className="px-4 py-3">Model</th>
                <th className="px-4 py-3">Mimari</th>
                <th className="px-4 py-3">Görev</th>
                <th className="px-4 py-3">mAP@50</th>
                <th className="px-4 py-3">mAP@50-95</th>
                <th className="px-4 py-3">F1</th>
                <th className="px-4 py-3">Süre</th>
                <th className="px-4 py-3">Maliyet</th>
                <th className="px-4 py-3">EVREN</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E2D4A] text-slate-200">
              {runs.map((r) => (
                <tr key={r.model_name} className="hover:bg-[#111C33]/60">
                  <td className="px-4 py-3 font-semibold text-white">{r.model_name}</td>
                  <td className="px-4 py-3 text-slate-300">{r.family}</td>
                  <td className="px-4 py-3 uppercase text-cyan-300">{r.mission}</td>
                  <td className="px-4 py-3 font-mono font-bold text-emerald-400">%{r.map50}</td>
                  <td className="px-4 py-3 font-mono">%{r.map50_95}</td>
                  <td className="px-4 py-3 font-mono">%{r.f1}</td>
                  <td className="px-4 py-3 font-mono">{r.duration_min} dk</td>
                  <td className="px-4 py-3 font-mono text-cyan-300">{r.cost_cr} CR</td>
                  <td className="px-4 py-3">
                    {r.evren_url && (
                      <a
                        href={r.evren_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-cyan-400 hover:underline"
                      >
                        Aç <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
