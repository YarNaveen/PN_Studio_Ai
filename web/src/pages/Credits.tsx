import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useMe } from "../api/useMe";
import { Button, Notice } from "../components/ui";
import type { Packs } from "../types/api";

export default function Credits() {
  const { me, refresh } = useMe();
  const [packs, setPacks] = useState<Packs | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  useEffect(() => {
    api
      .packs()
      .then(setPacks)
      .catch((e: Error) => setError(e.message));
  }, []);

  const buy = async (id: string) => {
    setBusy(id);
    setError(null);
    try {
      const m = await api.buy(id);
      await refresh();
      setDone(`Added. You now have ${m.credits} credits.`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="max-w-xl">
      <h1 className="text-4xl font-extrabold tracking-tight">Credits</h1>
      {me && (
        <p className="mt-2 text-lg">
          You have <strong>{me.credits} credits</strong>. A film with AI motion uses{" "}
          {me.ai_film_cost}. Films with photo motion are always free (with a small watermark).
        </p>
      )}
      {packs?.mock && (
        <div className="mt-6">
          <Notice>Test mode: no money is charged. Real payments come later.</Notice>
        </div>
      )}
      {me && !me.logged_in ? (
        <p className="mt-6 text-lg">
          <Link to="/login?new=1&next=/credits" className="font-bold text-peacock underline">
            Create an account
          </Link>{" "}
          to get credits.
        </p>
      ) : (
        <ul className="mt-6 divide-y divide-mist border-y border-mist">
          {packs?.packs.map((p) => (
            <li key={p.id} className="flex items-center justify-between gap-4 py-4">
              <div>
                <div className="text-2xl font-extrabold">{p.credits} credits</div>
                <div className="text-slate">
                  ₹{p.price_inr}, enough for {Math.floor(p.credits / (me?.ai_film_cost || 10))} AI
                  films
                </div>
              </div>
              <Button disabled={busy !== null || !packs.mock} onClick={() => buy(p.id)}>
                {busy === p.id ? "Adding..." : packs.mock ? "Add (test)" : "Coming soon"}
              </Button>
            </li>
          ))}
        </ul>
      )}
      {done && (
        <div className="mt-4">
          <Notice>{done}</Notice>
        </div>
      )}
      {error && (
        <div className="mt-4">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
    </div>
  );
}
