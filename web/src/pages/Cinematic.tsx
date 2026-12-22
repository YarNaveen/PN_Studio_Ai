import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useMe } from "../api/useMe";
import { CameraPicker, LookPicker, lookSwatch } from "../components/cinematic/Pickers";
import { Notice } from "../components/ui";
import type { CinematicPresets, Job } from "../types/api";

type Mode = "text" | "photo";
type Panel = "look" | "camera" | "more" | null;
type Scene = { prompt: string; camera: string };

const IDEAS = [
  {
    title: "South Indian wedding",
    text: "A South Indian wedding in a mandapam, family celebrating",
    look: "wedding",
  },
  {
    title: "Diwali night",
    text: "Diwali night on a street of glowing diyas, families and fireworks",
    look: "festive",
  },
  {
    title: "Temple at sunrise",
    text: "Golden sunrise over misty hills and an old stone temple",
    look: "warm_film",
  },
  {
    title: "Rainy market",
    text: "Rain on a busy Indian street market, colourful umbrellas, neon",
    look: "blockbuster",
  },
];

const LENGTHS: { s: number; label: string }[] = [
  { s: 10, label: "10 sec" },
  { s: 30, label: "30 sec" },
  { s: 60, label: "1 min" },
];

const QUALITIES = [
  { id: "fast", label: "Fast", note: "480p, sharpened to 720p" },
  { id: "hd", label: "HD 720p", note: "native 720p" },
  { id: "best", label: "Best 1080p", note: "1080p, extra-smooth 48 fps" },
] as const;
type Quality = (typeof QUALITIES)[number]["id"];

// Measured on the RTX 3050 laptop: minutes per ~5 s window of the take.
const MIN_PER_WINDOW: Record<Quality, number> = { fast: 2, hd: 5, best: 7 };

const ASPECTS = [
  { id: "16:9", label: "Wide 16:9" },
  { id: "9:16", label: "Tall 9:16" },
  { id: "1:1", label: "Square 1:1" },
];

/** Same rule as the backend (pipeline/cinematic.py windows_for). */
function windowsFor(seconds: number): number {
  const frames = Math.round((seconds * 24) / 4) * 4 + 1;
  return frames <= 121 ? 1 : 1 + Math.ceil((frames - 121) / 120);
}

function formatMinutes(min: number): string {
  if (min < 60) return `about ${Math.ceil(min)} min`;
  const h = Math.floor(min / 60);
  const m = Math.round((min % 60) / 5) * 5;
  return `about ${h} h${m ? ` ${m} min` : ""}`;
}

const chip = (on: boolean) =>
  `shrink-0 rounded-full px-3.5 py-1.5 text-sm ${on ? "bg-ink text-paper font-bold" : "bg-white/8 text-ink/85 hover:bg-white/15"}`;

export default function Cinematic() {
  const navigate = useNavigate();
  const { me, refresh } = useMe();
  const [p, setP] = useState<CinematicPresets | null>(null);
  const [films, setFilms] = useState<Job[]>([]);
  const [mode, setMode] = useState<Mode>("text");
  const [idea, setIdea] = useState("");
  const [length, setLength] = useState(10);
  const [look, setLook] = useState("blockbuster");
  const [camera, setCamera] = useState("auto");
  const [quality, setQuality] = useState<Quality>("hd");
  const [aspect, setAspect] = useState("16:9");
  const [bars, setBars] = useState(true);
  const [scenes, setScenes] = useState<Scene[] | null>(null);
  const [planning, setPlanning] = useState(false);
  const [photo, setPhoto] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [panel, setPanel] = useState<Panel>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ideaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    api
      .cinematicPresets()
      .then(setP)
      .catch((e: Error) => setError(e.message));
    api
      .jobs(40)
      .then((list) => setFilms(list.items.filter((j) => j.occasion === "cinematic")))
      .catch(() => undefined); // the gallery is a bonus
  }, []);
  const preview = useMemo(() => (photo ? URL.createObjectURL(photo) : null), [photo]);
  useEffect(() => () => void (preview && URL.revokeObjectURL(preview)), [preview]);

  if (!p)
    return error ? <Notice tone="error">{error}</Notice> : <p className="text-slate">Loading…</p>;

  const windows = windowsFor(length);
  const minutes = windows * MIN_PER_WINDOW[quality];
  const cost = p.cost * Math.max(1, Math.ceil(windows / p.shots_per_price));
  const lookLabel = p.looks.find((l) => l.id === look)?.label ?? look;
  const camLabel = (id: string) =>
    id === "auto" ? "Auto" : (p.cameras.find((c) => c.id === id)?.label ?? id);

  const planScenes = async () => {
    if (!idea.trim()) {
      setError("Write your idea first.");
      ideaRef.current?.focus();
      return;
    }
    setPlanning(true);
    setError(null);
    try {
      const plan = await api.planCinematic(idea, windows);
      setScenes(plan.shots);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPlanning(false);
    }
  };

  const missing = !idea.trim()
    ? "Describe your video first."
    : mode === "photo" && !photo
      ? "Add a photo, or switch to Text to video."
      : mode === "photo" && !consent
        ? "Confirm you may use this photo."
        : null;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (missing) {
      setError(missing);
      ideaRef.current?.focus();
      return;
    }
    setBusy(true);
    setError(null);
    const form = new FormData();
    const shots = scenes ?? [{ prompt: idea.trim(), camera: "push_in" }];
    form.append("shots", JSON.stringify(shots.filter((s) => s.prompt.trim())));
    form.append("length", String(length));
    form.append("look", look);
    form.append("aspect", aspect);
    form.append("quality", quality);
    form.append("letterbox", String(bars && aspect === "16:9"));
    if (camera !== "auto") form.append("camera", camera);
    if (mode === "photo" && photo) {
      form.append("image", photo);
      form.append("consent", "true");
    }
    try {
      const job = await api.createCinematic(form);
      refresh();
      navigate(`/jobs/${job.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="relative pb-80 pt-4 sm:pb-64">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl">Cinematic</h1>
          <p className="mt-1 text-lg text-ink/70">
            One idea in, one continuous film out. No cuts, no stitching.
          </p>
        </div>
        <div role="tablist" className="inline-flex rounded-full bg-white/8 p-1">
          {(
            [
              ["text", "Text to video"],
              ["photo", "Photo to video"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={mode === id}
              onClick={() => setMode(id)}
              className={`rounded-full px-4 py-1.5 text-sm font-medium ${mode === id ? "bg-peacock text-paper" : "text-ink/80"}`}
            >
              {label}
            </button>
          ))}
        </div>
      </header>

      {/* Stage: your films, then ideas to start from */}
      {films.length > 0 && (
        <section className="mt-8" aria-label="Your cinematic videos">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {films.map((j) => (
              <FilmCard key={j.id} job={j} />
            ))}
          </div>
        </section>
      )}
      <section className="mt-8" aria-label="Ideas to start from">
        <h2 className="text-lg font-bold">
          {films.length ? "Try another idea" : "Start from an idea"}
        </h2>
        <div className="mt-3 grid grid-cols-2 gap-3 xl:grid-cols-4">
          {IDEAS.map((it) => (
            <button
              key={it.title}
              type="button"
              onClick={() => {
                setIdea(it.text);
                setLook(it.look);
                setScenes(null);
                ideaRef.current?.focus();
              }}
              className="group relative aspect-[16/10] overflow-hidden rounded-2xl text-left"
            >
              <span
                className="absolute inset-0 transition-transform duration-700 group-hover:scale-110"
                style={{ background: lookSwatch(it.look) }}
                aria-hidden
              />
              <span className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/25 to-transparent" />
              <span className="absolute inset-x-0 bottom-0 p-3 sm:p-4">
                <span className="block font-bold sm:text-lg">{it.title}</span>
                <span className="mt-0.5 hidden text-sm text-ink/75 sm:block">{it.text}</span>
              </span>
            </button>
          ))}
        </div>
      </section>

      {/* Scene plan: how the one take evolves */}
      {scenes && (
        <section className="mt-8" aria-label="Scenes in your video">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold">Scenes in your take</h2>
            <button
              type="button"
              onClick={() => setScenes(null)}
              className="text-sm text-slate hover:text-ink"
            >
              Clear scenes
            </button>
          </div>
          <p className="text-sm text-slate">
            Still one continuous video. Each scene guides about 5 seconds of it; edit any of them.
          </p>
          <ol className="mt-3 flex snap-x gap-3 overflow-x-auto pb-2">
            {scenes.map((s, i) => (
              <li key={i} className="glass w-72 shrink-0 snap-start rounded-xl p-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-bold text-marigold">
                    {i * 5}–{Math.min(length, (i + 1) * 5)} s
                  </span>
                  <span className="text-slate">
                    {camLabel(camera === "auto" ? s.camera : camera)}
                  </span>
                </div>
                <textarea
                  aria-label={`Scene ${i + 1}`}
                  value={s.prompt}
                  rows={4}
                  maxLength={400}
                  onChange={(e) =>
                    setScenes(
                      scenes.map((x, k) => (k === i ? { ...x, prompt: e.target.value } : x)),
                    )
                  }
                  className="mt-2 w-full resize-none rounded-lg bg-black/30 p-2 text-sm"
                />
              </li>
            ))}
          </ol>
        </section>
      )}

      {/* Composer: docked at the bottom */}
      <div className="fixed inset-x-0 bottom-0 z-20 px-3 pb-3 sm:px-6 md:left-64">
        <div className="composer mx-auto max-w-5xl rounded-3xl p-3 sm:p-4">
          {panel && (
            <div className="mb-3 max-h-[45vh] overflow-y-auto rounded-2xl bg-black/40 p-3">
              <div className="mb-2 flex items-center justify-between">
                <h2 className="font-bold">
                  {panel === "look"
                    ? "Film look"
                    : panel === "camera"
                      ? "Camera move (hover to preview)"
                      : "Quality and shape"}
                </h2>
                <button
                  type="button"
                  onClick={() => setPanel(null)}
                  className="rounded-full bg-white/10 px-3 py-1 text-sm hover:bg-white/20"
                >
                  Done
                </button>
              </div>
              {panel === "look" && <LookPicker looks={p.looks} value={look} onChange={setLook} />}
              {panel === "camera" && (
                <CameraPicker cameras={p.cameras} value={camera} onChange={setCamera} />
              )}
              {panel === "more" && (
                <div className="grid gap-4">
                  <Field label="Quality">
                    {QUALITIES.map((q) => (
                      <button
                        key={q.id}
                        type="button"
                        aria-pressed={quality === q.id}
                        onClick={() => setQuality(q.id)}
                        className={chip(quality === q.id)}
                      >
                        {q.label}
                      </button>
                    ))}
                    <span className="text-sm text-slate">
                      {QUALITIES.find((q) => q.id === quality)?.note}
                    </span>
                  </Field>
                  <Field label="Shape">
                    {ASPECTS.map((a) => (
                      <button
                        key={a.id}
                        type="button"
                        aria-pressed={aspect === a.id}
                        onClick={() => setAspect(a.id)}
                        className={chip(aspect === a.id)}
                      >
                        {a.label}
                      </button>
                    ))}
                  </Field>
                  {aspect === "16:9" && (
                    <label className="flex items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        checked={bars}
                        onChange={(e) => setBars(e.target.checked)}
                        className="h-4 w-4 accent-peacock"
                      />
                      Cinema bars (2.39:1)
                    </label>
                  )}
                </div>
              )}
            </div>
          )}

          {mode === "photo" && (
            <div className="mb-3 flex flex-wrap items-center gap-3 text-sm">
              <label className="cursor-pointer rounded-xl border border-dashed border-mist px-3 py-2 hover:border-peacock focus-within:border-peacock">
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="sr-only"
                  onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
                />
                {photo ? "Change photo" : "+ Add the first frame"}
              </label>
              {preview && (
                <img
                  src={preview}
                  alt="First frame"
                  className="h-12 w-12 rounded-lg object-cover"
                />
              )}
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="h-4 w-4 accent-peacock"
                />
                I may use this photo. Faces stay real.
              </label>
            </div>
          )}

          <div className="flex items-end gap-3">
            <textarea
              ref={ideaRef}
              aria-label="Describe your video"
              value={idea}
              onChange={(e) => {
                setIdea(e.target.value);
                setScenes(null);
              }}
              rows={2}
              maxLength={400}
              placeholder="Describe your video: a South Indian wedding in a mandapam, family celebrating…"
              className="min-h-14 flex-1 resize-none bg-transparent px-2 py-1 text-lg placeholder:text-slate/60 focus:outline-none"
            />
            <button
              type="submit"
              disabled={busy}
              className="shrink-0 rounded-2xl bg-gradient-to-br from-marigold to-peacock px-5 py-3 text-left font-bold text-paper shadow-[0_8px_30px_rgb(240_122_95/0.35)] disabled:opacity-60"
            >
              <span className="block text-lg leading-tight">{busy ? "Sending…" : "Generate"}</span>
              <span className="block text-xs font-medium opacity-80">
                {me?.logged_in ? `${cost} credits` : "Free test"} · {formatMinutes(minutes)}
              </span>
            </button>
          </div>

          <div className="mt-3 flex items-center gap-2 overflow-x-auto pb-1" aria-label="Settings">
            {LENGTHS.map((l) => (
              <button
                key={l.s}
                type="button"
                aria-pressed={length === l.s}
                aria-label={`Length ${l.label}`}
                onClick={() => {
                  setLength(l.s);
                  setScenes(null);
                }}
                className={chip(length === l.s)}
              >
                {l.label}
              </button>
            ))}
            <span className="mx-1 h-6 w-px shrink-0 bg-white/15" aria-hidden />
            <button
              type="button"
              aria-expanded={panel === "look"}
              onClick={() => setPanel(panel === "look" ? null : "look")}
              className={chip(panel === "look")}
            >
              <span
                className="mr-1.5 inline-block h-3 w-3 rounded-full align-[-1px]"
                style={{ background: lookSwatch(look) }}
                aria-hidden
              />
              {lookLabel}
            </button>
            <button
              type="button"
              aria-expanded={panel === "camera"}
              onClick={() => setPanel(panel === "camera" ? null : "camera")}
              className={chip(panel === "camera")}
            >
              Camera: {camLabel(camera)}
            </button>
            <button
              type="button"
              aria-expanded={panel === "more"}
              onClick={() => setPanel(panel === "more" ? null : "more")}
              className={chip(panel === "more")}
            >
              {QUALITIES.find((q) => q.id === quality)?.label} · {aspect}
            </button>
            <button
              type="button"
              onClick={planScenes}
              disabled={planning}
              className="ml-auto shrink-0 rounded-full border border-marigold/50 px-3.5 py-1.5 text-sm text-marigold hover:bg-marigold/10 disabled:opacity-60"
            >
              {planning ? "Planning…" : scenes ? "Re-plan scenes" : "Plan scenes"}
            </button>
          </div>

          {error && (
            <div className="mt-3">
              <Notice tone="error">{error}</Notice>
            </div>
          )}
          {length >= 30 && (
            <p className="mt-2 text-xs text-slate">
              Long videos run in the background on our GPU. You can close this page; the video
              appears here and in My videos when it's ready.
            </p>
          )}
        </div>
      </div>
    </form>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <fieldset>
      <legend className="mb-1.5 text-sm font-bold">{label}</legend>
      <div className="flex flex-wrap items-center gap-1.5">{children}</div>
    </fieldset>
  );
}

/** A finished film plays on hover; one still rendering shows its progress. */
function FilmCard({ job }: { job: Job }) {
  const video = useRef<HTMLVideoElement>(null);
  const final = job.final;
  const play = () => void video.current?.play().catch(() => undefined);
  const stop = () => video.current?.pause();
  return (
    <Link
      to={`/jobs/${job.id}`}
      className="group relative block aspect-video overflow-hidden rounded-2xl bg-panel"
      onMouseEnter={play}
      onMouseLeave={stop}
      onFocus={play}
      onBlur={stop}
    >
      {final?.url ? (
        <video
          ref={video}
          src={final.url}
          poster={final.thumbnail_url ?? undefined}
          muted
          loop
          playsInline
          preload="none"
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
        />
      ) : (
        <div className="grid h-full place-items-center bg-gradient-to-br from-white/5 to-transparent">
          <div className="w-2/3 text-center">
            <p className="text-sm text-ink/80">
              {job.status === "failed"
                ? "This video didn't finish"
                : job.progress_message || "Waiting for the GPU…"}
            </p>
            {job.status !== "failed" && (
              <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-marigold to-peacock"
                  style={{ width: `${Math.max(4, job.progress)}%` }}
                />
              </div>
            )}
          </div>
        </div>
      )}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 to-transparent p-3">
        <p className="truncate font-medium">{job.title_text}</p>
        <p className="text-xs text-ink/70">
          {job.duration} s{final?.url ? " · AI-generated" : ""}
        </p>
      </div>
    </Link>
  );
}
