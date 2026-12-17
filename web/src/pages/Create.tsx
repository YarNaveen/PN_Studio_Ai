import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useMe } from "../api/useMe";
import { useTemplates } from "../api/useTemplates";
import { Bilingual, Button, Notice } from "../components/ui";
import type { Aspect, Lang } from "../types/api";

const ASPECT_LABEL: Record<Aspect, string> = {
  "9:16": "Tall, for Reels and Status",
  "16:9": "Wide, for TV and YouTube",
  "1:1": "Square, for posts",
};

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <fieldset className="grid sm:grid-cols-[3rem_1fr] gap-x-4 gap-y-3 py-8 border-t border-mist">
      <legend className="contents">
        <span aria-hidden="true" className="text-3xl font-extrabold text-marigold leading-none">
          {n}
        </span>
        <span className="text-2xl font-bold sm:col-start-2">{title}</span>
      </legend>
      <div className="sm:col-start-2">{children}</div>
    </fieldset>
  );
}

const choice = (on: boolean) =>
  `rounded-lg border-2 px-4 py-3 text-left ${
    on ? "border-peacock bg-peacock/5" : "border-mist hover:border-slate"
  }`;

export default function Create() {
  const { data: t, error: tError } = useTemplates();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { me, refresh } = useMe();

  const [occasion, setOccasion] = useState(params.get("occasion") ?? "");
  const [photos, setPhotos] = useState<File[]>([]);
  const [title, setTitle] = useState(params.get("title") ?? "");
  const [names, setNames] = useState("");
  const [date, setDate] = useState("");
  const [language, setLanguage] = useState<Lang>(params.get("language") ?? "en");
  const [duration, setDuration] = useState(15);
  const [aspect, setAspect] = useState<Aspect>("9:16");
  const [voiceover, setVoiceover] = useState(params.get("voice") === "1");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const thumbs = useMemo(() => photos.map((f) => URL.createObjectURL(f)), [photos]);
  useEffect(() => () => thumbs.forEach((u) => URL.revokeObjectURL(u)), [thumbs]);

  if (tError) return <Notice tone="error">{tError}</Notice>;
  if (!t) return <p className="text-slate">Loading...</p>;

  const maxBytes = t.max_mb_per_photo * 1024 * 1024;
  const addPhotos = (list: FileList | null) => {
    if (!list) return;
    const ok = Array.from(list).filter((f) => /image\/(jpeg|png|webp)/.test(f.type));
    const tooBig = ok.filter((f) => f.size > maxBytes);
    const next = [...photos, ...ok.filter((f) => f.size <= maxBytes)].slice(0, t.max_photos);
    setPhotos(next);
    setError(
      tooBig.length
        ? `${tooBig.length} photo(s) are bigger than ${t.max_mb_per_photo} MB and were left out.`
        : ok.length < list.length
          ? "Only JPG, PNG and WEBP photos can be used."
          : null,
    );
  };

  const missing = !occasion
    ? "Choose an occasion."
    : photos.length < t.min_photos
      ? `Add at least ${t.min_photos} photos.`
      : !consent
        ? "Confirm you may use these photos."
        : null;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (missing) return setError(missing);
    setBusy(true);
    setError(null);
    const form = new FormData();
    photos.forEach((f) => form.append("photos", f));
    Object.entries({
      occasion,
      title_text: title,
      names,
      date_text: date,
      language,
      duration: String(duration),
      aspect,
      voiceover: String(voiceover),
      consent: "true",
    }).forEach(([k, v]) => form.append(k, v));
    try {
      const job = await api.createJob(form);
      refresh();
      navigate(`/jobs/${job.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="max-w-3xl">
      <h1 className="text-4xl font-extrabold tracking-tight">Make a film</h1>
      <p className="mt-2 text-slate text-lg">
        You'll see two short previews first. Pick the one you like for the full film.
      </p>
      {me?.logged_in && (
        <p className="mt-1 text-slate">
          {me.films_today} of {me.films_per_day} films started today.
        </p>
      )}

      <div className="mt-8">
        <Step n={1} title="What's the occasion?">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {t.occasions.map((o) => (
              <button
                type="button"
                key={o.id}
                aria-pressed={occasion === o.id}
                onClick={() => setOccasion(o.id)}
                className={`${choice(occasion === o.id)} text-lg font-bold`}
              >
                <Bilingual en={o.name.en} hi={o.name.hi} />
              </button>
            ))}
          </div>
        </Step>

        <Step n={2} title="Add your photos">
          <p className="text-slate">
            {t.min_photos} to {t.max_photos} photos, up to {t.max_mb_per_photo} MB each. Location
            data is removed when you upload.
          </p>
          <label className="mt-3 flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-slate/50 px-4 py-8 text-center hover:border-peacock focus-within:border-peacock">
            <span className="font-bold text-peacock">Choose photos</span>
            <span className="text-sm text-slate">JPG, PNG or WEBP</span>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              className="sr-only"
              onChange={(e) => {
                addPhotos(e.target.files);
                e.target.value = "";
              }}
            />
          </label>
          {photos.length > 0 && (
            <>
              <p className="mt-4 font-medium">
                {photos.length} of {t.max_photos} photos. They appear in this order.
              </p>
              <ul className="mt-2 grid grid-cols-3 sm:grid-cols-5 gap-2">
                {photos.map((f, i) => (
                  <li key={thumbs[i]} className="relative">
                    <img
                      src={thumbs[i]}
                      alt={`Photo ${i + 1}`}
                      className="aspect-square w-full rounded-md object-cover"
                    />
                    <button
                      type="button"
                      onClick={() => setPhotos(photos.filter((_, j) => j !== i))}
                      className="absolute right-1 top-1 rounded-full bg-ink/80 px-2 text-sm text-paper"
                      aria-label={`Remove photo ${i + 1} (${f.name})`}
                    >
                      ✕
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Step>

        <Step n={3} title="Words on screen">
          <p className="text-slate">
            All optional. Leave the title empty to use the occasion's own.
          </p>
          <div className="mt-3 grid gap-3">
            {(
              [
                ["Title", title, setTitle, "Happy 25th Anniversary"],
                ["Names", names, setNames, "Meena & Raj"],
                ["Date", date, setDate, "14 February 2026"],
              ] as const
            ).map(([label, value, set, ph]) => (
              <label key={label} className="grid gap-1">
                <span className="font-medium">{label}</span>
                <input
                  value={value}
                  maxLength={120}
                  onChange={(e) => set(e.target.value)}
                  placeholder={ph}
                  className="rounded-lg border-2 border-mist bg-white/5 px-3 py-2 text-lg focus:border-peacock focus:outline-none"
                />
              </label>
            ))}
            <div>
              <span className="font-medium">Language of the titles and voice</span>
              <div className="mt-1 flex flex-wrap gap-2">
                {Object.entries(t.language_names).map(([code, name]) => {
                  const main = language === "both" ? "hi" : language.split("+")[0];
                  return (
                    <button
                      type="button"
                      key={code}
                      aria-pressed={main === code}
                      onClick={() =>
                        setLanguage(
                          code === "en"
                            ? "en"
                            : language.includes("+") || language === "both"
                              ? `${code}+en`
                              : code,
                        )
                      }
                      className={choice(main === code)}
                    >
                      {name}
                    </button>
                  );
                })}
              </div>
              {language !== "en" && (
                <label className="mt-3 flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={language.includes("+") || language === "both"}
                    onChange={(e) => {
                      const main = language === "both" ? "hi" : language.split("+")[0];
                      setLanguage(e.target.checked ? `${main}+en` : main);
                    }}
                    className="h-5 w-5 accent-peacock"
                  />
                  Also in English
                </label>
              )}
            </div>
          </div>
          <label className="mt-5 flex items-start gap-3 text-lg">
            <input
              type="checkbox"
              checked={voiceover}
              onChange={(e) => setVoiceover(e.target.checked)}
              className="mt-1.5 h-5 w-5 accent-peacock"
            />
            <span>
              Add a spoken greeting
              <span className="block text-base text-slate">
                A warm voice says the title and your names, in the language you picked. The music
                gets quieter while it speaks.
              </span>
            </span>
          </label>
        </Step>

        <Step n={4} title="Length and shape">
          <div className="flex flex-wrap gap-2">
            {t.durations.map((d) => (
              <button
                type="button"
                key={d}
                aria-pressed={duration === d}
                onClick={() => setDuration(d)}
                className={choice(duration === d)}
              >
                {d} seconds
              </button>
            ))}
          </div>
          <div className="mt-3 grid sm:grid-cols-3 gap-2">
            {t.aspects.map((a) => (
              <button
                type="button"
                key={a}
                aria-pressed={aspect === a}
                onClick={() => setAspect(a)}
                className={`${choice(aspect === a)} flex items-center gap-3`}
              >
                <span
                  aria-hidden="true"
                  className="shrink-0 rounded-sm border-2 border-current text-peacock"
                  style={{
                    width: a === "16:9" ? 32 : a === "1:1" ? 22 : 16,
                    height: a === "9:16" ? 28 : a === "1:1" ? 22 : 18,
                  }}
                />
                <span>{ASPECT_LABEL[a]}</span>
              </button>
            ))}
          </div>
        </Step>

        <Step n={5} title="Your permission">
          <label className="flex items-start gap-3 text-lg">
            <input
              type="checkbox"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              className="mt-1.5 h-5 w-5 accent-peacock"
            />
            <span>
              These are my photos, or I have permission from the people in them to make this video.
            </span>
          </label>
        </Step>
      </div>

      <div className="border-t border-mist pt-8 flex flex-wrap items-center gap-4">
        <Button type="submit" disabled={busy}>
          {busy ? "Uploading photos..." : "Make my previews"}
        </Button>
        {missing && !error && <span className="text-slate">{missing}</span>}
      </div>
      {error && (
        <div className="mt-4">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
    </form>
  );
}
