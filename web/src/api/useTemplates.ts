import { useEffect, useState } from "react";
import type { Occasion, Templates } from "../types/api";
import { api } from "./client";

let cache: Templates | null = null;

/** Occasions + limits from the server (fetched once per page load). */
export function useTemplates(): { data: Templates | null; error: string | null } {
  const [data, setData] = useState<Templates | null>(cache);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (cache) return;
    api
      .templates()
      .then((t) => {
        cache = t;
        setData(t);
      })
      .catch((e: Error) => setError(e.message));
  }, []);
  return { data, error };
}

export function occasionName(t: Templates | null, id: string): Occasion["name"] {
  return t?.occasions.find((o) => o.id === id)?.name ?? { en: id, hi: "" };
}
