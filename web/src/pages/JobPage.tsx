import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useMe } from "../api/useMe";
import { occasionName, useTemplates } from "../api/useTemplates";
import Progress from "../components/Progress";
import { AiLabel, Bilingual, Button, Notice } from "../components/ui";
import type { Job, Render } from "../types/api";

const BUSY = ["uploaded", "queued_preview", "rendering_preview", "queued_final", "rendering_final"];
const POLL_MS = 2000;

const STYLE_NAME: Record<string, string> = {
  romantic: "Romantic",
  festive: "Festive",
  memories: "Warm memories",
  elegant: "Elegant",
  tribute: "Gentle tribute",
};

function Video({ r, aspect, poster = true }: { r: Render; aspect: string; poster?: boolean }) {
  const ratio =
    aspect === "9:16" ? "aspect-[9/16]" : aspect === "1:1" ? "aspect-square" : "aspect-video";
  return (
    <video
      key={r.url}
      src={r.url ?? undefined}
      poster={poster ? (r.thumbnail_url ?? undefined) : undefined}
      controls
      playsInline
      preload="metadata"
      className={`w-full ${ratio} rounded-lg bg-ink object-contain`}
    />
  );
}

export default function JobPage() {
  const { id = "" } = useParams();
  const { data: t } = useTemplates();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);
  const [copied, setCopied] = useState(false);
  const [picked, setPicked] = useState<"A" | "B" | null>(null);
  const { me, refresh } = useMe();

  const load = useCallback(
    () =>
      api
        .job(id)
        .then((j) => {
          setJob(j);
          setError(null);
        })
        .catch((e: Error) => setError(e.message)),
    [id],
  );

  useEffect(() => {
    load();
  }, [load]);

  const busy = job ? BUSY.includes(job.status) : false;
  useEffect(() => {
    if (!busy) return;
    const timer = window.setInterval(load, POLL_MS);
    return () => window.clearInterval(timer);
  }, [busy, load]);

  const act = async (fn: () => Promise<Job>) => {
    setActing(true);
    try {
      setJob(await fn());
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setActing(false);
    }
  };

  if (!job)
    return error ? <Notice tone="error">{error}</Notice> : <p className="text-slate">Loading...</p>;

  const name = occasionName(t, job.occasion);
  const roundsLeft = job.max_preview_rounds - job.preview_round;
  // Tall videos side by side on wide screens; wide videos stacked.
  const pairCols = job.aspect === "16:9" ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2";

  return (
    <div>
      <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight">
        <Bilingual en={name.en} hi={name.hi} />
      </h1>
      <p className="mt-1 text-slate">
        {[job.names, `${job.photo_count} photos`, `${job.duration} seconds`]
          .filter(Boolean)
          .join(", ")}
      </p>

      <div className="mt-10">
        {busy && <Progress job={job} />}

        {job.status === "awaiting_choice" && (
          <section>
            <h2 className="text-2xl font-bold">Which one feels right?</h2>
            <p className="mt-1 text-slate">
              Short previews of the first few photos. Your full film will use all of them.
            </p>
            <div className={`mt-6 grid ${pairCols} gap-8 max-w-3xl`}>
              {job.previews.map((p) => (
                <div key={p.id}>
                  <Video r={p} aspect={job.aspect} />
                  <div className="mt-3 flex items-center justify-between gap-3">
                    <span className="text-lg font-bold">{STYLE_NAME[p.style] ?? p.style}</span>
                    <Button
                      kind={picked === p.option ? "primary" : "quiet"}
                      aria-pressed={picked === p.option}
                      disabled={acting}
                      onClick={() => setPicked(p.option)}
                    >
                      {picked === p.option ? "Chosen" : "Use this one"}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
            {picked && (
              <div className="mt-8 max-w-3xl border-l-4 border-marigold pl-5" aria-live="polite">
                <h3 className="text-xl font-bold">How should we make your film?</h3>
                {me?.logged_in ? (
                  <>
                    <div className="mt-3 flex flex-wrap items-center gap-3">
                      <Button
                        disabled={acting || me.credits < me.ai_film_cost}
                        onClick={() =>
                          act(() => api.choose(job.id, picked, true)).then(() => refresh())
                        }
                      >
                        With AI motion, {me.ai_film_cost} credits
                      </Button>
                      <Button
                        kind="quiet"
                        disabled={acting}
                        onClick={() => act(() => api.choose(job.id, picked, false))}
                      >
                        Free version
                      </Button>
                    </div>
                    <p className="mt-2 text-slate">
                      AI motion gently brings faces in your photos to life, with no watermark. The
                      free version moves the camera over your photos and adds a small watermark. You
                      have {me.credits} credits
                      {me.credits < me.ai_film_cost && (
                        <>
                          {" "}
                          (
                          <Link to="/credits" className="underline">
                            get more
                          </Link>
                          )
                        </>
                      )}
                      . If AI motion can't be used on your photos, the credits come back.
                    </p>
                  </>
                ) : (
                  <Button
                    className="mt-3"
                    disabled={acting}
                    onClick={() => act(() => api.choose(job.id, picked, true))}
                  >
                    Make my film
                  </Button>
                )}
              </div>
            )}
            <div className="mt-8">
              {roundsLeft > 0 ? (
                <Button
                  kind="quiet"
                  disabled={acting}
                  onClick={() => act(() => api.reject(job.id))}
                >
                  Show me two different styles
                </Button>
              ) : (
                <p className="text-slate">These are the last two styles for this film.</p>
              )}
            </div>
          </section>
        )}

        {job.status === "done" && job.final && (
          <section className="max-w-3xl">
            <div className={job.aspect === "16:9" ? "" : "max-w-sm"}>
              <Video r={job.final} aspect={job.aspect} />
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <a
                href={job.final.url ?? undefined}
                download={`pn-studio-${job.occasion}.mp4`}
                className="rounded-lg bg-peacock px-5 py-2.5 font-bold text-paper hover:bg-peacock-dark"
              >
                Download video
              </a>
              <Button
                kind="quiet"
                onClick={async () => {
                  await navigator.clipboard.writeText(new URL(job.final!.url!, location.href).href);
                  setCopied(true);
                }}
              >
                {copied ? "Link copied (works for 6 hours)" : "Copy link"}
              </Button>
              {job.final.ai_generated && <AiLabel />}
            </div>
            <p className="mt-3 text-sm text-slate">
              {job.final.resolution}, {Math.round(job.final.duration_s)} seconds.
              {job.final.ai_generated
                ? ` ${job.final.ai_clips} moment(s) were animated by AI; faces were checked against your photos.`
                : job.paid
                  ? " Made with photo motion; AI motion wasn't possible on these photos, so your credits were returned."
                  : " Free version: photo motion with a small watermark."}{" "}
              Sharing to WhatsApp and the M&M app is coming soon.
            </p>
            {job.poster?.url && (
              <div className="mt-10">
                <h2 className="text-2xl font-bold">Your greeting card</h2>
                <p className="mt-1 text-slate">A still card to send on its own.</p>
                <img
                  src={job.poster.url}
                  alt="Greeting card made from your first photo"
                  className="mt-4 w-full max-w-xs rounded-lg"
                />
                <a
                  href={job.poster.url}
                  download={`pn-studio-${job.occasion}-card.png`}
                  className="mt-3 inline-block font-bold text-peacock underline underline-offset-4 decoration-2 decoration-mist hover:decoration-marigold"
                >
                  Download card
                </a>
              </div>
            )}
          </section>
        )}

        {job.status === "failed" && (
          <Notice tone="error">
            {job.error_message ?? "This film couldn't be made."}{" "}
            <Link to="/create" className="underline font-bold">
              Start again
            </Link>
          </Notice>
        )}
        {job.status === "cancelled" && <Notice>This film was cancelled.</Notice>}
        {job.status === "closed_no_choice" && (
          <Notice>
            No preview was chosen.{" "}
            <Link to="/create" className="underline font-bold">
              Start a new film
            </Link>{" "}
            to try different photos.
          </Notice>
        )}
        {job.status === "expired" && (
          <Notice>This film's files were deleted after the storage period.</Notice>
        )}

        {busy && (
          <Button
            kind="quiet"
            className="mt-6 px-0"
            disabled={acting}
            onClick={() => act(() => api.cancel(job.id))}
          >
            Cancel
          </Button>
        )}
        {error && (
          <div className="mt-4">
            <Notice tone="error">{error}</Notice>
          </div>
        )}
      </div>
    </div>
  );
}
