import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useMe } from "../api/useMe";
import { Button, Notice } from "../components/ui";

const field =
  "rounded-lg border-2 border-mist bg-white/5 px-3 py-2 text-lg focus:border-peacock focus:outline-none";

export default function Login() {
  const [params] = useSearchParams();
  const [mode, setMode] = useState<"login" | "register">(params.get("new") ? "register" : "login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { signIn } = useMe();
  const navigate = useNavigate();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r =
        mode === "login"
          ? await api.login(email, password)
          : await api.register(email, password, name);
      signIn(r.token, r.me);
      navigate(params.get("next") ?? "/create");
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  };

  const isNew = mode === "register";
  return (
    <form onSubmit={submit} className="max-w-md">
      <h1 className="text-4xl font-extrabold tracking-tight">
        {isNew ? "Create your account" : "Log in"}
      </h1>
      <p className="mt-2 text-lg text-slate">
        {isNew
          ? "Free. You get 20 credits to try AI motion."
          : "Welcome back. Your films are waiting."}
      </p>
      <div className="mt-8 grid gap-4">
        {isNew && (
          <label className="grid gap-1">
            <span className="font-medium">Your name</span>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoComplete="name"
              className={field}
            />
          </label>
        )}
        <label className="grid gap-1">
          <span className="font-medium">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            className={field}
          />
        </label>
        <label className="grid gap-1">
          <span className="font-medium">Password</span>
          <input
            type="password"
            required
            minLength={isNew ? 8 : undefined}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={isNew ? "new-password" : "current-password"}
            className={field}
          />
          {isNew && <span className="text-sm text-slate">At least 8 characters.</span>}
        </label>
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-4">
        <Button type="submit" disabled={busy}>
          {busy ? "Please wait..." : isNew ? "Create account" : "Log in"}
        </Button>
        <Button
          type="button"
          kind="quiet"
          onClick={() => {
            setMode(isNew ? "login" : "register");
            setError(null);
          }}
        >
          {isNew ? "I already have an account" : "Create a new account"}
        </Button>
      </div>
      {error && (
        <div className="mt-4">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
    </form>
  );
}
