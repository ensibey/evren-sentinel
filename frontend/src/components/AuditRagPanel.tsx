import { useEffect, useState } from "react";
import { Download, FileText, Search, Upload } from "lucide-react";
import { api } from "../api";
import type { Citation, RagDocument } from "../types";

const PRESET_QUESTIONS = [
  "Şantiyede baret zorunluluğu ve ihlal aksiyonu nedir?",
  "PCB üzerinde kısa devre veya eksik delik tespitinde ne yapılır?",
  "Üretim alanında yangın ve duman algılanınca prosedür nedir?",
];

export function AuditRagPanel() {
  const [docs, setDocs] = useState<RagDocument[]>([]);
  const [question, setQuestion] = useState<string>(PRESET_QUESTIONS[0]);
  const [answer, setAnswer] = useState<string>("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [reportMd, setReportMd] = useState<string>("");
  const [loadingQuery, setLoadingQuery] = useState<boolean>(false);
  const [loadingReport, setLoadingReport] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);

  const loadDocs = () => {
    api.getDocuments().then((res) => setDocs(res.documents)).catch(() => {});
  };

  useEffect(() => {
    loadDocs();
    void runQuery(PRESET_QUESTIONS[0]);
  }, []);

  const runQuery = async (q: string) => {
    if (!q.trim()) return;
    setLoadingQuery(true);
    try {
      const res = await api.queryRag(q);
      setAnswer(res.answer);
      setCitations(res.citations);
    } finally {
      setLoadingQuery(false);
    }
  };

  const handleUploadPdf = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    try {
      await api.ingestPdf(file);
      loadDocs();
    } finally {
      setUploading(false);
    }
  };

  const handleGenerateReport = async () => {
    setLoadingReport(true);
    try {
      const res = await api.generateReport();
      setReportMd(res.markdown);
    } finally {
      setLoadingReport(false);
    }
  };

  const downloadReport = () => {
    const blob = new Blob([reportMd], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "EVREN_Sentinel_Denetim_Raporu.md";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      <div className="lg:col-span-4 space-y-4">
        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4 space-y-3">
          <h2 className="text-sm font-semibold text-white">
            Mevzuat &amp; Kalite Dokümanları (dots-ocr + Embedding)
          </h2>
          <label className="flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-[#111C33] border border-dashed border-cyan-500/40 hover:border-cyan-400 text-xs font-medium text-cyan-200 cursor-pointer transition">
            <Upload className="w-4 h-4" />
            {uploading ? "İndeksleniyor..." : "Yeni Yönetmelik PDF Yükle"}
            <input
              type="file"
              accept=".pdf"
              className="hidden"
              onChange={(e) => handleUploadPdf(e.target.files?.[0])}
            />
          </label>
          <div className="space-y-2">
            {docs.map((d) => (
              <div key={d.id} className="bg-[#111C33] border border-[#1E2D4A] rounded-xl p-3 text-xs">
                <div className="font-semibold text-slate-100">{d.title}</div>
                <div className="text-slate-400 mt-1">
                  {d.filename} • {d.page_count} sayfa • {d.chunk_count} madde parçası
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Vardiya Denetim Raporu
          </h3>
          <button
            onClick={handleGenerateReport}
            disabled={loadingReport}
            className="w-full py-2.5 px-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white flex items-center justify-center gap-2 transition"
          >
            <FileText className="w-4 h-4" />
            {loadingReport ? "Hazırlanıyor..." : "Vardiya Denetim Raporu Üret"}
          </button>
          {reportMd && (
            <button
              onClick={downloadReport}
              className="w-full py-2 px-3 rounded-xl bg-[#111C33] border border-[#1E2D4A] hover:border-cyan-400 text-xs text-cyan-300 flex items-center justify-center gap-2 transition"
            >
              <Download className="w-4 h-4" />
              Markdown İndir (.md)
            </button>
          )}
        </div>
      </div>

      <div className="lg:col-span-8 space-y-4">
        <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4 space-y-3">
          <div className="flex flex-wrap gap-2">
            {PRESET_QUESTIONS.map((pq) => (
              <button
                key={pq}
                onClick={() => {
                  setQuestion(pq);
                  void runQuery(pq);
                }}
                className="text-[11px] px-2.5 py-1 rounded-lg bg-[#111C33] border border-[#1E2D4A] text-slate-300 hover:border-cyan-400/50 transition"
              >
                {pq}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && void runQuery(question)}
              placeholder="Yönetmelikte madde ara veya soru sor..."
              className="flex-1 bg-[#111C33] border border-[#1E2D4A] rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-cyan-400"
            />
            <button
              onClick={() => void runQuery(question)}
              disabled={loadingQuery}
              className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white flex items-center gap-1.5"
            >
              <Search className="w-4 h-4" />
              {loadingQuery ? "Aranıyor..." : "Sorgula"}
            </button>
          </div>

          {answer && (
            <div className="bg-[#111C33] border border-[#1E2D4A] rounded-xl p-4 space-y-3">
              <div className="text-sm text-slate-100 whitespace-pre-wrap leading-relaxed">{answer}</div>
              <div className="flex flex-wrap gap-2 pt-2 border-t border-[#1E2D4A]">
                {citations.map((c) => (
                  <span
                    key={c.ref}
                    className="text-[11px] px-2.5 py-1 rounded-lg bg-cyan-500/10 border border-cyan-500/30 text-cyan-300"
                  >
                    [{c.ref}] Sayfa {c.page} • {c.section.slice(0, 40)}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {reportMd && (
          <div className="bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Oluşturulan Denetim Raporu Önizleme
            </h3>
            <pre className="bg-[#060B18] border border-[#1E2D4A] rounded-xl p-4 text-xs text-slate-200 whitespace-pre-wrap font-mono max-h-80 overflow-y-auto">
              {reportMd}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
