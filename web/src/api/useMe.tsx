import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { Me } from "../types/api";
import { api, token } from "./client";

interface MeState {
  me: Me | null;
  /** True when the server wants a login and we have none (or it expired). */
  needsLogin: boolean;
  refresh: () => Promise<void>;
  signIn: (t: string, me: Me) => void;
  signOut: () => void;
}

const MeContext = createContext<MeState | null>(null);

export function MeProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [needsLogin, setNeedsLogin] = useState(false);

  const refresh = useCallback(
    () =>
      api
        .me()
        .then((m) => {
          setMe(m);
          setNeedsLogin(false);
        })
        .catch((e: { status?: number }) => {
          if (e.status === 401) {
            token.clear();
            setMe(null);
            setNeedsLogin(true);
          }
        }),
    [],
  );

  useEffect(() => {
    refresh();
  }, [refresh]);

  const signIn = (t: string, m: Me) => {
    token.set(t);
    setMe(m);
    setNeedsLogin(false);
  };
  const signOut = () => {
    token.clear();
    setMe(null);
    refresh();
  };

  return (
    <MeContext.Provider value={{ me, needsLogin, refresh, signIn, signOut }}>
      {children}
    </MeContext.Provider>
  );
}

export function useMe(): MeState {
  const ctx = useContext(MeContext);
  if (!ctx) throw new Error("useMe outside MeProvider");
  return ctx;
}
