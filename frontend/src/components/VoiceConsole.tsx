import { useRef, useState } from "react";
import { Mic, Send, Square, Volume2 } from "lucide-react";
import { api } from "../api";
import type { Citation } from "../types";

const VOICE_PRESETS = [
  "Son kritik olayları ve yönetmelik gereğini özetle.",
  "PCB üretim hattında kısa devre tespit edilirse ne yapılmalı?",
  "Baretsiz çalışan ihlali için İSG yaptırımı nedir?",
  "Vardiyadaki acil durum risk durumunu bildir.",
];

export function VoiceConsole() {
  const [voice, setVoice] = useState<string>("emre");
  const [textInput, setTextInput] = useState<string>(VOICE_PRESETS[0]);
  const [recording, setRecording] = useState<boolean>(false);
  const [busy, setBusy] = useState<boolean>(false);
  const [transcript, setTranscript] = useState<string>("");
  const [answer, setAnswer] = useState<string>("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [audioSrc, setAudioSrc] = useState<string>("");

  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const handleVoiceResult = (res: {
    transcript: string;
    answer: string;
    citations: Citation[];
    audio_base64: string;
    audio_mime: string;
  }) => {
    setTranscript(res.transcript);
    setAnswer(res.answer);
    setCitations(res.citations);
    setAudioSrc(`data:${res.audio_mime};base64,${res.audio_base64}`);
  };

  const sendTextCommand = async (cmd: string) => {
    if (!cmd.trim()) return;
    setBusy(true);
    try {
      const res = await api.voiceText(cmd, voice);
      handleVoiceResult(res);
    } finally {
      setBusy(false);
    }
  };

  const toggleRecording = async () => {
    if (recording && recorderRef.current) {
      recorderRef.current.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        setBusy(true);
        try {
          const res = await api.voiceAudio(blob, voice);
          handleVoiceResult(res);
        } finally {
          setBusy(false);
        }
      };
      recorderRef.current = rec;
      rec.start();
      setRecording(true);
    } catch {
      // Fallback gracefully if no microphone permission in headless/desktop environment
      await sendTextCommand(textInput);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      <div className="lg:col-span-5 bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-5 space-y-5">
        <div>
          <h2 className="text-base font-semibold text-white">
            Türkçe Sesli Komuta &amp; Anons (qwen3-asr-1.7b + voxcpm2)
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Mikrofonla Türkçe komut verin veya hazır komutlardan birini çalıştırın.
          </p>
        </div>

        <div className="flex items-center justify-between bg-[#111C33] border border-[#1E2D4A] rounded-xl p-3">
          <span className="text-xs text-slate-300">TTS Ses Karakteri (48 kHz)</span>
          <select
            value={voice}
            onChange={(e) => setVoice(e.target.value)}
            className="bg-[#060B18] border border-[#1E2D4A] rounded-lg px-2.5 py-1 text-xs text-cyan-300"
          >
            <option value="emre">Emre (Komuta)</option>
            <option value="ece">Ece (Denetim)</option>
            <option value="deniz">Deniz</option>
            <option value="kaan">Kaan</option>
          </select>
        </div>

        <div className="flex flex-col items-center py-4">
          <button
            onClick={toggleRecording}
            disabled={busy}
            className={`w-20 h-20 rounded-full flex items-center justify-center border-2 transition ${
              recording
                ? "bg-red-600/30 border-red-400 text-red-300 animate-pulse"
                : "bg-blue-600/20 border-cyan-400/70 text-cyan-300 hover:bg-blue-600/30"
            }`}
          >
            {recording ? <Square className="w-7 h-7" /> : <Mic className="w-8 h-8" />}
          </button>
          <span className="text-xs text-slate-400 mt-2.5">
            {recording ? "Dinleniyor... Durdurmak için tıklayın" : "Bas-Konuş (Mikrofon)"}
          </span>
        </div>

        <div className="space-y-2">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Hızlı Komut Şablonları
          </div>
          {VOICE_PRESETS.map((p) => (
            <button
              key={p}
              onClick={() => {
                setTextInput(p);
                void sendTextCommand(p);
              }}
              className="w-full text-left text-xs px-3 py-2 rounded-xl bg-[#111C33] border border-[#1E2D4A] text-slate-300 hover:border-cyan-400/50 transition"
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <div className="lg:col-span-7 bg-[#0D1526] border border-[#1E2D4A] rounded-2xl p-5 flex flex-col justify-between space-y-4">
        <div className="space-y-4">
          <div className="flex gap-2">
            <input
              type="text"
              value={textInput}
              onChange={(e) => setTextInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && void sendTextCommand(textInput)}
              placeholder="Sesli veya yazılı komuta mesajı..."
              className="flex-1 bg-[#111C33] border border-[#1E2D4A] rounded-xl px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-cyan-400"
            />
            <button
              onClick={() => void sendTextCommand(textInput)}
              disabled={busy}
              className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white flex items-center gap-1.5"
            >
              <Send className="w-4 h-4" />
              {busy ? "İşleniyor..." : "Gönder"}
            </button>
          </div>

          {transcript && (
            <div className="bg-[#111C33] border border-[#1E2D4A] rounded-xl p-3.5">
              <div className="text-[11px] uppercase tracking-wider text-slate-400 mb-1">
                ASR Transkript
              </div>
              <div className="text-sm text-cyan-200">{transcript}</div>
            </div>
          )}

          {answer ? (
            <div className="bg-[#111C33] border border-[#1E2D4A] rounded-xl p-4 space-y-3">
              <div className="text-[11px] uppercase tracking-wider text-slate-400">
                Komuta Merkezi Yanıtı
              </div>
              <div className="text-sm text-slate-100 leading-relaxed">{answer}</div>
              {citations.length > 0 && (
                <div className="flex flex-wrap gap-2 pt-2 border-t border-[#1E2D4A]">
                  {citations.map((c) => (
                    <span
                      key={c.ref}
                      className="text-[11px] px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-300 border border-cyan-500/30"
                    >
                      [{c.ref}] Sayfa {c.page}
                    </span>
                  ))}
                </div>
              )}
              {audioSrc && (
                <div className="pt-2 flex items-center gap-3">
                  <Volume2 className="w-4 h-4 text-cyan-400" />
                  <audio controls src={audioSrc} className="w-full h-9" />
                </div>
              )}
            </div>
          ) : (
            <div className="border border-dashed border-[#1E2D4A] rounded-xl p-10 text-center text-sm text-slate-500">
              Komuta yanıtı ve sentezlenen 48 kHz Türkçe ses burada görüntülenecek.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
