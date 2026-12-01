export type Mission = "pcb" | "isg" | "yangin";

export interface Detection {
  raw_label: string;
  tr_label: string;
  display_tr: string;
  domain: string;
  severity: "KRITIK" | "ORTA" | "BILGI";
  confidence: number;
  bbox: [number, number, number, number];
  track_id: number;
  in_roi: boolean;
  incident_id?: number;
}

export interface Incident {
  id: number;
  created_at: string;
  mission: string;
  source_name: string;
  tr_label: string;
  display_tr: string;
  confidence: number;
  track_id: number;
  bbox: number[];
  in_roi: boolean;
  stage2_verdict: "KRITIK" | "ORTA" | "YANLIS_ALARM" | "BEKLEMEDE";
  stage2_reason: string;
  stage2_action: string;
  guard_safe: boolean;
  tts_script: string;
  image_b64_thumb: string;
}

export interface SampleScene {
  id: string;
  mission: Mission;
  title: string;
  filename: string;
  image_url: string;
}

export interface SystemStatus {
  demo_mode: boolean;
  has_api_key: boolean;
  api_calls_used: number;
  max_api_calls: number;
  incidents_total: number;
  incidents_critical: number;
  documents_total: number;
  benchmarks_total: number;
}

export interface RagDocument {
  id: number;
  title: string;
  filename: string;
  page_count: number;
  chunk_count: number;
  created_at: string;
}

export interface Citation {
  ref: number;
  document: string;
  page: number;
  section: string;
  excerpt: string;
}

export interface BenchmarkRun {
  id: number;
  model_name: string;
  family: string;
  dataset_name: string;
  mission: string;
  map50: number;
  map50_95: number;
  precision: number;
  recall: number;
  f1: number;
  duration_min: number;
  cost_cr: number;
  source: string;
  evren_url: string;
}
