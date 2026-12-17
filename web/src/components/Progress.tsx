import type { Job } from "../types/api";

/** Progress bar + the worker's friendly message. */
export default function Progress({ job }: { job: Job }) {
  const waiting = job.status.startsWith("queued");
  const pct = waiting ? 0 : job.progress;
  return (
    <div className="max-w-xl" aria-live="polite">
      <p className="text-2xl font-bold">
        {waiting
          ? job.queue_position && job.queue_position > 1
            ? `Waiting in line: ${job.queue_position - 1} ahead of you`
            : "Starting soon..."
          : job.progress_message || "Working on it..."}
      </p>
      <div
        className="mt-4 h-2 w-full rounded-full bg-mist overflow-hidden"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
      >
        <div
          className="h-full bg-marigold transition-[width] duration-700 ease-out"
          style={{ width: `${Math.max(pct, waiting ? 0 : 4)}%` }}
        />
      </div>
      <p className="mt-2 text-slate">
        {job.status.includes("final")
          ? "Your film takes a few minutes. You can leave this page and come back."
          : "Two short previews usually take under a minute."}
      </p>
    </div>
  );
}
