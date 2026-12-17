import { useEffect, useState } from "react";
import { api } from "../api/client";
import { Notice } from "../components/ui";
import type { Health, Stats } from "../types/api";

function Row({ label, value }: { label: string; value: string | number }) {
  return (
    <tr className="border-b border-mist">
      <th scope="row" className="py-2 pr-6 text-left font-medium text-slate">
        {label}
      </th>
      <td className="py-2 text-right font-bold tabular-nums">{value}</td>
    </tr>
  );
}

export default function Admin() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.stats(), api.health()])
      .then(([s, h]) => {
        setStats(s);
        setHealth(h);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <Notice tone="error">{error}</Notice>;
  if (!stats || !health) return <p className="text-slate">Loading...</p>;

  return (
    <div className="max-w-xl">
      <h1 className="text-4xl font-extrabold tracking-tight">Admin</h1>
      <h2 className="mt-8 text-xl font-bold">System</h2>
      <table className="mt-2 w-full">
        <tbody>
          <Row
            label="Database"
            value={health.db.ok ? `OK (${health.db.kind})` : `Down (${health.db.error})`}
          />
          <Row
            label="GPU"
            value={health.gpu ? health.gpu.name.replace("NVIDIA GeForce ", "") : "None found"}
          />
          {health.gpu && <Row label="Free GPU memory" value={`${health.gpu.vram_free_mb} MB`} />}
          <Row label="Jobs waiting" value={stats.queue_length} />
        </tbody>
      </table>
      <h2 className="mt-8 text-xl font-bold">Films</h2>
      <table className="mt-2 w-full">
        <tbody>
          <Row label="All jobs" value={stats.jobs_total} />
          <Row label="Last 24 hours" value={stats.jobs_last_24h} />
          {Object.entries(stats.jobs_by_status).map(([k, v]) => (
            <Row key={k} label={`Status: ${k.replaceAll("_", " ")}`} value={v} />
          ))}
          <Row label="Finished films" value={stats.renders_final} />
          <Row label="Average GPU time per film" value={`${stats.avg_gpu_seconds_per_final} s`} />
          <Row label="AI clip attempts" value={stats.ai_runs} />
          <Row
            label="AI attempts that failed"
            value={`${Math.round(stats.ai_run_failure_rate * 100)}%`}
          />
          <Row
            label="Photos kept still because a face changed"
            value={stats.face_drift_fallbacks}
          />
        </tbody>
      </table>
    </div>
  );
}
