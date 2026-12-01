import { useEffect, useState } from "react";
import { Activity, Award, FileSearch, Mic, Radio, ShieldAlert } from "lucide-react";
import { api } from "./api";
import emblemSvg from "./assets/evren-emblem.svg";
import { AuditRagPanel } from "./components/AuditRagPanel";
import { LiveMonitor } from "./components/LiveMonitor";
import { ModelArena } from "./components/ModelArena";
import { TriageFeed } from "./components/TriageFeed";
import { VoiceConsole } from "./components/VoiceConsole";
import type { SystemStatus } from "./types";

type TabId = "monitor" | "triage" | "rag" | "voice" | "arena";

const TABS: { id: TabId; label: string; icon: typeof Radio }[] = [
  { id: "monitor", label: "Canlı Komuta", icon: Radio },
  { id: "triage", label: "AI Doğrulama", icon: ShieldAlert },
  { id: "rag", label: "Mevzuat RAG", icon: FileSearch },
  { id: "voice", label: "Sesli Komuta", icon: Mic },
  { id: "arena", label: "Model Arena", icon: Award },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>("monitor");
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [refreshSignal, setRefreshSignal] = useState<number>(0);

  const loadStatus = () => {
    api.getStatus().then(setStatus).catch(() => {});
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const notifyActivity = () => {
    setRefreshSignal((n) => n + 1);
    loadStatus();
  };

  const toggleMode = async () => {
    if (!status) return;
    try {
      await api.setMode(!status.demo_mode);
      loadStatus();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Mod değiştirilemedi");
    }
  };

  return (
    <div className="min-h-screen bg-[#060B18] text-slate-100 flex flex-col">
      {/* Header */}
      <header className="border-b border-[#1E2D4A] bg-[#091022]/90 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <img src={emblemSvg} alt="EVREN-Sentinel" className="w-9 h-9" />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-lg font-bold tracking-tight text-white">EVREN-Sentinel</span>
                <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-cyan-500/15 border border-cyan-500/30 text-cyan-300">
                  v0.1.0
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                Çok-Modlu Yerli Yapay Zekâ Komuta Merkezi • Vision + VLM + Hibrit RAG + Ses
              </p>
            </div>
          </div>

          {/* Live Status Pills */}
          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            <div className="flex items-center gap-2 bg-[#0D1526] border border-[#1E2D4A] rounded-xl px-3 py-1.5">
              <Activity className="w-3.5 h-3.5 text-cyan-400" />
              <span className="text-slate-400">Olay:</span>
              <span className="font-mono font-semibold text-white">{status?.incidents_total ?? 0}</span>
              <span className="text-slate-600">|</span>
              <span className="text-red-400 font-mono font-semibold">
                {status?.incidents_critical ?? 0} Kritik
              </span>
            </div>

            <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-xl px-3 py-1.5 font-mono text-slate-300">
              API: {status?.api_calls_used ?? 0}/{status?.max_api_calls ?? 50}
            </div>

            <button
              onClick={toggleMode}
              title={
                status?.has_api_key
                  ? "Demo / Canlı EVREN modu değiştir"
                  : "Canlı mod için .env içinde EVREN_API_KEY tanımlanmalıdır"
              }
              className={`px-3 py-1.5 rounded-xl font-semibold border transition ${
                status?.demo_mode
                  ? "bg-amber-500/15 border-amber-500/40 text-amber-300"
                  : "bg-emerald-500/15 border-emerald-500/40 text-emerald-300"
              }`}
            >
              {status?.demo_mode ? "DEMO MODU (0 CR)" : "CANLI EVREN"}
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex gap-1 overflow-x-auto pb-2">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition ${
                  active
                    ? "bg-blue-600 text-white shadow-lg shadow-blue-600/20"
                    : "text-slate-400 hover:text-white hover:bg-[#0D1526]"
                }`}
              >
                <Icon className="w-4 h-4" />
                {t.label}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {activeTab === "monitor" && <LiveMonitor onActivity={notifyActivity} />}
        {activeTab === "triage" && (
          <TriageFeed refreshSignal={refreshSignal} onActivity={notifyActivity} />
        )}
        {activeTab === "rag" && <AuditRagPanel />}
        {activeTab === "voice" && <VoiceConsole />}
        {activeTab === "arena" && <ModelArena />}
      </main>
    </div>
  );
}
