import type { ButtonHTMLAttributes, ReactNode } from "react";

type Kind = "primary" | "quiet";

export function Button({
  kind = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { kind?: Kind }) {
  const look =
    kind === "primary"
      ? "bg-peacock text-paper hover:bg-peacock-dark disabled:bg-mist disabled:text-slate"
      : "bg-transparent text-peacock underline underline-offset-4 decoration-2 decoration-mist hover:decoration-marigold";
  return (
    <button
      className={`rounded-lg px-5 py-2.5 font-bold text-[16px] disabled:cursor-not-allowed ${look} ${className}`}
      {...props}
    />
  );
}

export function Notice({
  tone = "info",
  children,
}: {
  tone?: "info" | "error";
  children: ReactNode;
}) {
  const look = tone === "error" ? "border-rani text-rani" : "border-peacock text-ink";
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`border-l-4 pl-4 py-1 ${look}`}>
      {children}
    </div>
  );
}

/** The bilingual name: English and Hindi at the same weight, side by side. */
export function Bilingual({
  en,
  hi,
  className = "",
}: {
  en: string;
  hi: string;
  className?: string;
}) {
  return (
    <span className={`inline-flex flex-wrap items-baseline gap-x-2 ${className}`}>
      <span>{en}</span>
      {hi && (
        <span lang="hi" className="text-peacock">
          {hi}
        </span>
      )}
    </span>
  );
}

export function AiLabel() {
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full border border-rani px-3 py-0.5 text-sm font-medium text-rani"
      title="Some moments were animated by AI. Faces were checked against your photos."
    >
      <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
        <path d="M5 0l1.3 3.7L10 5 6.3 6.3 5 10 3.7 6.3 0 5l3.7-1.3z" fill="currentColor" />
      </svg>
      AI-generated motion
    </span>
  );
}
