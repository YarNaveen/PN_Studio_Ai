import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useMe } from "../api/useMe";
import { Notice } from "../components/ui";
import type { CinematicPresets } from "../types/api";

type Mode = "text" | "photo";
type ShotDraft = { prompt: string; camera: string };

const IDEAS = [
  "A young couple in silk clothes walking through a courtyard of glowing diyas at night",
  "Fireworks bursting over old rooftops strung with lights, festival night",
  "Golden sunrise over misty green hills, a temple bell ringing far away",
  "Rain falling on a busy street market, colourful umbrellas, neon reflections",
];

const ASPECTS: { id: string; label: string }[] = [
  { id: "16:9", label: "Wide 16:9" },
  { id: "9:16", label: "Tall 9:16" },
  { id: "1:1", label: "Square" },
];

// Rough minutes per shot on the RTX 3050 laptop (first shot is slower).
const MIN_PER_SHOT = { best: 8, hd: 6, fast: 2.5 } as const;
type Quality = keyof typeof MIN_PER_SHOT;

const chip = (on: boolean) =>
  `rounded-full px-3.5 py-1.5 text-sm ${on ? "bg-ink text-paper font-bold" : "bg-white/8 text-ink/85 hover:bg-white/15"}`;

export default function Cinematic() {
  const navigate = useNavigate();
  const { me, refresh } = useMe();
  const [p, setP] = useState<CinematicPresets | null>(null);
  const [mode, setMode] = useState<Mode>("text");
  const [shots, setShots] = useState<ShotDraft[]>([{ prompt: "", camera: "push_in" }]);
  const [look, setLook] = useState("blockbuster");
  const [aspect, setAspect] = useState("16:9");
  const [seconds, setSeconds] = useState(4);
  const [bars, setBars] = useState(true);
  const [quality, setQuality] = useState<Quality>("hd");
  const [idea, setIdea] = useState("");
  const [planning, setPlanning] = useState(false);
  const [photo, setPhoto] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .cinematicPresets()
      .then(setP)
      .catch((e: Error) => setError(e.message));
  }, []);
  const preview = useMemo(() => (photo ? URL.createObjectURL(photo) : null), [photo]);
  useEffect(() => () => void (preview && URL.revokeObjectURL(preview)), [preview]);

  if (!p)
    return error ? <Notice tone="error">{error}</Notice> : <p className="text-slate">Loading…</p>;

  const filled = shots.filter((s) => s.prompt.trim());
  const minutes = Math.ceil(Math.max(1, filled.length) * MIN_PER_SHOT[quality]);
  const writeShots = async () => {
    if (!idea.trim()) return setError("Write your idea first.");
    setPlanning(true);
    setError(null);
    try {
      const plan = await api.planCinematic(idea, p.max_shots);
      setShots(plan.shots);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPlanning(false);
    }
  };
  const camLabel = (id: string) => p.cameras.find((c) => c.id === id)?.label ?? id;
  const setShot = (i: number, patch: Partial<ShotDraft>) =>
    setShots(shots.map((s, j) => (j === i ? { ...s, ...patch } : s)));

  const missing = !filled.length
    ? "Describe at least one shot."
    : mode === "photo" && !photo
      ? "Add a photo, or switch to Text to video."
      : mode === "photo" && !consent
        ? "Confirm you may use this photo."
        : null;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (missing) return setError(missing);
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append("shots", JSON.stringify(filled));
    form.append("look", look);
    form.append("aspect", aspect);
    form.append("seconds", String(seconds));
    form.append("letterbox", String(bars && aspect === "16:9"));
    form.append("quality", quality);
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
    <form onSubmit={submit} className="pt-6">
      <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight">Cinematic video</h1>
      <p className="mt-2 text-lg text-ink/75">
        Describe your shots, pick a camera move and a film look. We film each shot with AI and join
        them into one movie.
      </p>

      <div className="mt-8 grid gap-6 lg:grid-cols-[1fr_320px]">
        {/* Controls */}
        <div className="glass rounded-2xl p-5 sm:p-6">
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

          {mode === "photo" && (
            <div className="mt-5 flex flex-wrap items-center gap-4">
              <label className="cursor-pointer rounded-xl border-2 border-dashed border-mist px-5 py-4 hover:border-peacock">
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="sr-only"
                  onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
                />
                {photo ? "Change photo" : "Choose a photo"}
                <span className="block text-sm text-slate">It becomes the first frame</span>
              </label>
              {preview && <img src={preview} alt="" className="h-20 rounded-lg object-cover" />}
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="h-4 w-4 accent-peacock"
                />
                I may use this photo. Faces stay real: if the AI changes a face, we use a gentle
                photo move instead.
              </label>
            </div>
          )}

          <div className="mt-6 rounded-xl border border-marigold/30 bg-marigold/5 p-4">
            <label htmlFor="idea" className="font-bold">
              Your idea
            </label>
            <p className="text-sm text-slate">
              One line is enough. We write the shots for you: people, place, light and camera.
            </p>
            <div className="mt-2 flex flex-col gap-2 sm:flex-row">
              <input
                id="idea"
                value={idea}
                onChange={(e) => setIdea(e.target.value)}
                maxLength={400}
                placeholder="A South Indian wedding in a mandapam, family celebrating"
                className="flex-1 rounded-lg bg-black/30 px-3 py-2 text-lg placeholder:text-slate/60 focus:outline-none"
              />
              <button
                type="button"
                onClick={writeShots}
                disabled={planning}
                className="rounded-full bg-marigold px-5 py-2 font-bold text-paper disabled:opacity-60"
              >
                {planning ? "Writing…" : "Write my shots"}
              </button>
            </div>
          </div>

          <ol className="mt-6 grid gap-4">
            {shots.map((s, i) => (
              <li key={i} className="rounded-xl bg-black/25 p-4">
                <div className="flex items-center justify-between text-sm text-slate">
                  <span>Shot {i + 1}</span>
                  {shots.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setShots(shots.filter((_, j) => j !== i))}
                      className="hover:text-ink"
                    >
                      Remove
                    </button>
                  )}
                </div>
                <textarea
                  value={s.prompt}
                  onChange={(e) => setShot(i, { prompt: e.target.value })}
                  rows={2}
                  maxLength={400}
                  placeholder={IDEAS[i % IDEAS.length]}
                  aria-label={`Shot ${i + 1} description`}
                  className="mt-1 w-full resize-none bg-transparent text-lg placeholder:text-slate/60 focus:outline-none"
                />
                <div className="mt-2 flex flex-wrap gap-1.5" aria-label="Camera move">
                  {p.cameras.map((c) => (
                    <button
                      type="button"
                      key={c.id}
                      aria-pressed={s.camera === c.id}
                      onClick={() => setShot(i, { camera: c.id })}
                      className={chip(s.camera === c.id)}
                    >
                      {c.label}
                    </button>
                  ))}
                </div>
              </li>
            ))}
          </ol>
          {shots.length < p.max_shots && (
            <button
              type="button"
              onClick={() => setShots([...shots, { prompt: "", camera: "orbit_left" }])}
              className="mt-3 rounded-full bg-white/8 px-4 py-2 text-sm hover:bg-white/15"
            >
              + Add a shot
            </button>
          )}

          <fieldset className="mt-7">
            <legend className="font-bold">Film look</legend>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {p.looks.map((l) => (
                <button
                  type="button"
                  key={l.id}
                  aria-pressed={look === l.id}
                  onClick={() => setLook(l.id)}
                  className={chip(look === l.id)}
                >
                  {l.label}
                </button>
              ))}
            </div>
          </fieldset>

          <div className="mt-6 flex flex-wrap gap-8">
            <fieldset>
              <legend className="font-bold">Shape</legend>
              <div className="mt-2 flex gap-1.5">
                {ASPECTS.map((a) => (
                  <button
                    type="button"
                    key={a.id}
                    aria-pressed={aspect === a.id}
                    onClick={() => setAspect(a.id)}
                    className={chip(aspect === a.id)}
                  >
                    {a.label}
                  </button>
                ))}
              </div>
            </fieldset>
            <fieldset>
              <legend className="font-bold">Quality</legend>
              <div className="mt-2 flex gap-1.5">
                {(
                  [
                    ["best", "Best 1080p"],
                    ["hd", "HD 720p"],
                    ["fast", "Fast"],
                  ] as const
                ).map(([id, label]) => (
                  <button
                    type="button"
                    key={id}
                    aria-pressed={quality === id}
                    onClick={() => setQuality(id)}
                    className={chip(quality === id)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {quality === "best" && (
                <p className="mt-2 text-xs text-white/50">
                  Full HD 1080p with extra-smooth motion. A little slower than HD.
                </p>
              )}
            </fieldset>
            <fieldset>
              <legend className="font-bold">Seconds per shot</legend>
              <div className="mt-2 flex gap-1.5">
                {p.seconds.map((s) => (
                  <button
                    type="button"
                    key={s}
                    aria-pressed={seconds === s}
                    onClick={() => setSeconds(s)}
                    className={chip(seconds === s)}
                  >
                    {s}s
                  </button>
                ))}
              </div>
            </fieldset>
            {aspect === "16:9" && (
              <label className="flex items-center gap-2 self-end pb-1.5">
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
        </div>

        {/* Summary */}
        <aside className="glass h-fit rounded-2xl p-5 lg:sticky lg:top-6">
          <h2 className="font-bold">Your film</h2>
          <ol className="mt-3 grid gap-2 text-sm">
            {shots.map((s, i) => (
              <li key={i} className="flex gap-2">
                <span className="text-marigold font-bold">{i + 1}</span>
                <span className="min-w-0">
                  <span className="block truncate">{s.prompt || "Not described yet"}</span>
                  <span className="text-slate">
                    {camLabel(s.camera)} · {seconds}s
                  </span>
                </span>
              </li>
            ))}
          </ol>
          <dl className="mt-4 grid grid-cols-2 gap-y-1 text-sm">
            <dt className="text-slate">Length</dt>
            <dd>{Math.max(1, filled.length) * seconds} seconds</dd>
            <dt className="text-slate">Ready in</dt>
            <dd>about {minutes} min</dd>
            <dt className="text-slate">Cost</dt>
            <dd>{me?.logged_in ? `${p.cost} credits` : "Free (test mode)"}</dd>
          </dl>
          {error && (
            <div className="mt-4">
              <Notice tone="error">{error}</Notice>
            </div>
          )}
          <button
            type="submit"
            disabled={busy}
            className="mt-5 w-full rounded-full bg-peacock py-3 text-lg font-bold text-paper hover:bg-peacock-dark disabled:opacity-60"
          >
            {busy ? "Sending…" : "Generate"}
          </button>
          <p className="mt-3 text-xs text-slate">
            Made on our own GPU with open-source models. HD films every shot at 720p; Fast films at
            480p and sharpens to 720p.
          </p>
        </aside>
      </div>
    </form>
  );
}
