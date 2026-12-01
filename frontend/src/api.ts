import type {
  BenchmarkRun,
  Citation,
  Detection,
  Incident,
  RagDocument,
  SampleScene,
  SystemStatus,
} from "./types";

async function jsonFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getStatus: () => jsonFetch<SystemStatus>("/api/status"),
  setMode: (demo_mode: boolean) =>
    jsonFetch<{ demo_mode: boolean }>("/api/mode", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ demo_mode }),
    }),
  getSamples: () => jsonFetch<{ samples: SampleScene[] }>("/api/samples"),
  detect: (form: FormData) =>
    jsonFetch<{
      mission: string;
      source_name: string;
      demo_mode: boolean;
      detections: Detection[];
      incidents_created: Incident[];
    }>("/api/detect", { method: "POST", body: form }),
  getIncidents: (verdict = "ALL") =>
    jsonFetch<{ incidents: Incident[] }>(`/api/incidents?verdict=${encodeURIComponent(verdict)}`),
  triageIncident: (id: number) =>
    jsonFetch<Incident>(`/api/incidents/${id}/triage`, { method: "POST" }),
  speakIncident: async (id: number, voice = "emre"): Promise<Blob> => {
    const res = await fetch(`/api/incidents/${id}/speak?voice=${encodeURIComponent(voice)}`, {
      method: "POST",
    });
    if (!res.ok) throw new Error("TTS failed");
    return res.blob();
  },
  getDocuments: () => jsonFetch<{ documents: RagDocument[] }>("/api/rag/documents"),
  ingestPdf: (file: File, title?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (title) fd.append("title", title);
    return jsonFetch<RagDocument>("/api/rag/ingest", { method: "POST", body: fd });
  },
  queryRag: (question: string) =>
    jsonFetch<{ answer: string; citations: Citation[] }>("/api/rag/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, top_k: 4 }),
    }),
  generateReport: () =>
    jsonFetch<{
      markdown: string;
      summary: { total: number; kritik: number; orta: number; yanlis_alarm: number };
      citations: Citation[];
    }>("/api/rag/report", { method: "POST" }),
  voiceText: (text: string, voice = "emre") =>
    jsonFetch<{
      transcript: string;
      answer: string;
      citations: Citation[];
      audio_base64: string;
      audio_mime: string;
      voice: string;
    }>("/api/voice/text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, voice }),
    }),
  voiceAudio: (blob: Blob, voice = "emre") => {
    const fd = new FormData();
    fd.append("audio", blob, "command.webm");
    fd.append("voice", voice);
    return jsonFetch<{
      transcript: string;
      answer: string;
      citations: Citation[];
      audio_base64: string;
      audio_mime: string;
      voice: string;
    }>("/api/voice/command", { method: "POST", body: fd });
  },
  getBenchmarks: () => jsonFetch<{ benchmarks: BenchmarkRun[] }>("/api/benchmarks"),
};
