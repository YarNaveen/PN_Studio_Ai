import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { occasionName, useTemplates } from "../api/useTemplates";
import { Bilingual, Notice } from "../components/ui";
import type { Job } from "../types/api";

const STATUS: Record<string, string> = {
  uploaded: "Waiting",
  queued_preview: "Making previews",
  rendering_preview: "Making previews",
  awaiting_choice: "Pick a preview",
  queued_final: "Making your film",
  rendering_final: "Making your film",
  done: "Ready",
  failed: "Didn't work",
  cancelled: "Cancelled",
  closed_no_choice: "Closed",
  expired: "Deleted",
};

export default function MyVideos() {
  const { data: t } = useTemplates();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .jobs(50)
      .then((l) => setJobs(l.items))
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <Notice tone="error">{error}</Notice>;
  if (!jobs) return <p className="text-slate">Loading...</p>;

  return (
    <div>
      <h1 className="text-4xl font-extrabold tracking-tight">My videos</h1>
      {jobs.length === 0 ? (
        <p className="mt-6 text-lg">
          No films yet.{" "}
          <Link to="/create" className="font-bold text-peacock underline underline-offset-4">
            Make your first one
          </Link>
          .
        </p>
      ) : (
        <ul className="mt-6 divide-y divide-mist border-y border-mist">
          {jobs.map((j) => {
            const thumb = j.final?.thumbnail_url ?? j.previews[0]?.thumbnail_url;
            const name = occasionName(t, j.occasion);
            return (
              <li key={j.id}>
                <Link
                  to={`/jobs/${j.id}`}
                  className="flex items-center gap-4 py-3 hover:bg-mist/40"
                >
                  <div className="h-16 w-16 shrink-0 overflow-hidden rounded-md bg-mist">
                    {thumb && <img src={thumb} alt="" className="h-full w-full object-cover" />}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-lg font-bold">
                      <Bilingual en={name.en} hi={name.hi} />
                    </div>
                    <div className="text-sm text-slate truncate">
                      {[j.names, new Date(j.created_at).toLocaleDateString()]
                        .filter(Boolean)
                        .join(", ")}
                    </div>
                  </div>
                  <span
                    className={`text-sm font-medium ${
                      j.status === "done"
                        ? "text-peacock"
                        : j.status === "failed"
                          ? "text-rani"
                          : "text-slate"
                    }`}
                  >
                    {STATUS[j.status] ?? j.status}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
