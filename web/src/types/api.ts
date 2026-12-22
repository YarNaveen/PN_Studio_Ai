// Mirrors backend/pn_studio/schemas/jobs.py

/** "en", "hi", "te", ... or "<code>+en" (that language and English); "both" = "hi+en". */
export type Lang = string;
export type Aspect = "9:16" | "16:9" | "1:1";
export type JobStatus =
  | "created"
  | "uploaded"
  | "queued_preview"
  | "rendering_preview"
  | "awaiting_choice"
  | "queued_final"
  | "rendering_final"
  | "done"
  | "failed"
  | "cancelled"
  | "closed_no_choice"
  | "expired";

export interface Occasion {
  id: string;
  name: { en: string; hi: string } & Record<string, string>;
  styles: string[];
  title: { en: string; hi: string } & Record<string, string>;
}

export interface Templates {
  occasions: Occasion[];
  durations: number[];
  aspects: Aspect[];
  languages: Lang[];
  language_names: Record<string, string>;
  min_photos: number;
  max_photos: number;
  max_mb_per_photo: number;
  max_preview_rounds: number;
}

export interface Render {
  id: string;
  kind: "preview" | "final" | "poster";
  option: "A" | "B" | null;
  preview_round: number;
  style: string;
  url: string | null;
  thumbnail_url: string | null;
  duration_s: number;
  resolution: string;
  ai_generated: boolean;
  ai_clips: number;
  gpu_seconds: number;
  face_score: number | null;
  created_at: string;
}

export interface Job {
  id: string;
  occasion: string;
  title_text: string;
  names: string;
  date_text: string;
  language: Lang;
  duration: number;
  aspect: Aspect;
  status: JobStatus;
  progress: number;
  progress_message: string;
  preview_round: number;
  max_preview_rounds: number;
  chosen_option: "A" | "B" | null;
  error_message: string | null;
  photo_count: number;
  queue_position: number | null;
  previews: Render[];
  final: Render | null;
  poster: Render | null;
  voiceover: boolean;
  paid: boolean;
  created_at: string;
  updated_at: string;
}

export interface JobList {
  items: Job[];
  total: number;
  limit: number;
  offset: number;
}

export interface Me {
  id: string;
  email: string | null;
  name: string;
  is_admin: boolean;
  logged_in: boolean;
  credits: number;
  films_today: number;
  films_per_day: number;
  ai_film_cost: number;
}

export interface Packs {
  packs: { id: string; credits: number; price_inr: number }[];
  mock: boolean;
}

export interface Stats {
  users_total: number;
  credits_by_reason: Record<string, number>;
  jobs_total: number;
  jobs_by_status: Record<string, number>;
  jobs_last_24h: number;
  renders_final: number;
  avg_gpu_seconds_per_final: number;
  ai_runs: number;
  ai_run_failure_rate: number;
  face_drift_fallbacks: number;
  queue_length: number;
}

export interface Health {
  status: string;
  db: { ok: boolean; kind: string; error: string | null };
  gpu: { name: string; vram_total_mb: number; vram_free_mb: number } | null;
  queue_length: number;
}

export interface CinematicPresets {
  cameras: { id: string; label: string }[];
  looks: { id: string; label: string }[];
  seconds: number[];
  max_shots: number;
  lengths: number[]; // one continuous take: 10, 30, 60 s
  cost: number; // credits per `shots_per_price` windows
  shots_per_price: number;
}
