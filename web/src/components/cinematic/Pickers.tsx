import type { CSSProperties } from "react";

/** Colour swatch per film look: what the grade does, at a glance. */
const LOOK_SWATCH: Record<string, string> = {
  natural: "linear-gradient(135deg, #6f8f6a, #c9b18a 55%, #8fb3c9)",
  blockbuster: "linear-gradient(135deg, #0f4c5c, #1f6f7a 45%, #f08a3c)",
  warm_film: "linear-gradient(135deg, #7a3e1d, #d9894a 55%, #f4d29c)",
  vintage: "linear-gradient(135deg, #5b4a35, #a68a64 55%, #d8c7a2)",
  wedding: "linear-gradient(135deg, #8a1c3b, #e0a33a 55%, #f7dca0)",
  festive: "linear-gradient(135deg, #b0186a, #f0a202 55%, #ff6fae)",
  noir: "linear-gradient(135deg, #0d0d0d, #6b6b6b 55%, #e6e6e6)",
};

export function lookSwatch(id: string): string {
  return LOOK_SWATCH[id] ?? LOOK_SWATCH.natural;
}

type Preset = { id: string; label: string };

export function LookPicker({
  looks,
  value,
  onChange,
}: {
  looks: Preset[];
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
      {looks.map((l) => (
        <button
          key={l.id}
          type="button"
          aria-pressed={value === l.id}
          onClick={() => onChange(l.id)}
          className={`group rounded-xl p-1.5 text-left text-sm ${value === l.id ? "bg-white/15 ring-2 ring-marigold" : "hover:bg-white/8"}`}
        >
          <span
            className="block aspect-[4/3] rounded-lg"
            style={{ background: lookSwatch(l.id) }}
            aria-hidden
          />
          <span className="mt-1 block px-0.5">{l.label}</span>
        </button>
      ))}
    </div>
  );
}

/** A tiny scene (sky, hills, a lamp) that acts out the camera move on hover. */
function CameraScene({ move }: { move: string }) {
  return (
    <span className="relative block aspect-[16/10] overflow-hidden rounded-lg bg-[#1d1520]">
      <span
        className="cam-scene absolute inset-0"
        style={{ "--cam-move": `cam-${move}` } as CSSProperties}
        aria-hidden
      >
        <span className="absolute inset-0 bg-gradient-to-b from-[#3b2a4a] via-[#a2484f] to-[#f0a202]/70" />
        <span className="absolute -bottom-[30%] -left-[10%] h-[70%] w-[75%] rounded-[50%] bg-[#2a1a22]" />
        <span className="absolute -bottom-[38%] -right-[15%] h-[75%] w-[80%] rounded-[50%] bg-[#1a1016]" />
        <span className="absolute bottom-[26%] left-[46%] h-[22%] w-[8%] rounded-t-full bg-marigold shadow-[0_0_14px_4px_rgb(240_162_2/0.6)]" />
      </span>
    </span>
  );
}

export function CameraPicker({
  cameras,
  value,
  onChange,
}: {
  cameras: Preset[];
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
      <button
        type="button"
        aria-pressed={value === "auto"}
        onClick={() => onChange("auto")}
        className={`rounded-xl p-1.5 text-left text-sm ${value === "auto" ? "bg-white/15 ring-2 ring-marigold" : "hover:bg-white/8"}`}
      >
        <span className="grid aspect-[16/10] place-items-center rounded-lg bg-gradient-to-br from-peacock/40 to-marigold/30 text-xs font-bold">
          Director
        </span>
        <span className="mt-1 block px-0.5">Auto</span>
      </button>
      {cameras.map((c) => (
        <button
          key={c.id}
          type="button"
          aria-pressed={value === c.id}
          onClick={() => onChange(c.id)}
          className={`cam-tile rounded-xl p-1.5 text-left text-sm ${value === c.id ? "bg-white/15 ring-2 ring-marigold" : "hover:bg-white/8"}`}
        >
          <CameraScene move={c.id} />
          <span className="mt-1 block px-0.5">{c.label}</span>
        </button>
      ))}
    </div>
  );
}
