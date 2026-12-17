import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTemplates } from "../api/useTemplates";

// Card art per occasion: two warm colours, no stock photos (we never show other people's faces).
const ART: Record<string, [string, string]> = {
  wedding_anniversary: ["#b0186a", "#f0a202"],
  wedding: ["#f07a5f", "#7a1f3d"],
  birthday: ["#f0a202", "#e0457b"],
  diwali: ["#f0a202", "#5a1a0a"],
  christmas: ["#1f6b4a", "#b3261e"],
  eid: ["#0f5257", "#c9a227"],
  raksha_bandhan: ["#e0457b", "#f0a202"],
  babys_first_year: ["#7fb3d5", "#f3c6a5"],
  memorial: ["#3b3f5c", "#a9a0c8"],
  friendship: ["#f07a5f", "#2f7f7a"],
  general_memories: ["#6b4e9b", "#f07a5f"],
};

// Words people type → occasion (English, Hindi, Telugu, common spellings).
const GUESS: [RegExp, string][] = [
  [/anniversar|सालगिरह|పెళ్లి రోజు|వార్షికోత్సవ/i, "wedding_anniversary"],
  [/wedding|marriage|shaadi|शादी|పెళ్లి|vivah/i, "wedding"],
  [/birthday|bday|janamdin|जन्मदिन|పుట్టినరోజు/i, "birthday"],
  [/diwali|deepavali|दिवाली|దీపావళి/i, "diwali"],
  [/christmas|xmas|క్రిస్మస్/i, "christmas"],
  [/\beid\b|ramzan|ramadan|ईद|ఈద్/i, "eid"],
  [/rakhi|raksha|राखी|రాఖీ/i, "raksha_bandhan"],
  [/baby|first year|पहला साल|చిన్నారి/i, "babys_first_year"],
  [/memorial|tribute|remember|श्रद्धांजलि|నివాళి/i, "memorial"],
  [/friend|dost|दोस्त|స్నేహ/i, "friendship"],
];

const guess = (text: string) => GUESS.find(([re]) => re.test(text))?.[1] ?? "";

export default function Home() {
  const { data } = useTemplates();
  const navigate = useNavigate();
  const [idea, setIdea] = useState("");
  const [picked, setPicked] = useState("");
  const [lang, setLang] = useState(() => new URLSearchParams(location.search).get("lang") ?? "en");
  const [voice, setVoice] = useState(true);
  const row = useRef<HTMLUListElement>(null);

  const occasion = picked || guess(idea);
  const names = data?.language_names ?? { en: "English" };
  const singles = Object.keys(names);

  const start = (e: FormEvent) => {
    e.preventDefault();
    const q = new URLSearchParams({ language: lang === "en" ? "en" : `${lang}+en` });
    if (occasion) q.set("occasion", occasion);
    if (idea.trim()) q.set("title", idea.trim().slice(0, 120));
    if (voice) q.set("voice", "1");
    navigate(`/create?${q}`);
  };

  const scroll = (dir: number) => row.current?.scrollBy({ left: dir * 320, behavior: "smooth" });

  return (
    <div>
      <section className="pt-10 sm:pt-16 text-center">
        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight">Let's make a memory</h1>
        <p className="mt-3 text-lg sm:text-xl text-ink/80">
          Your family photos, as a short film with music, titles and a spoken greeting.
        </p>

        <form onSubmit={start} className="glass mx-auto mt-9 max-w-3xl rounded-2xl p-4 text-left">
          <label htmlFor="idea" className="sr-only">
            What is the moment?
          </label>
          <textarea
            id="idea"
            value={idea}
            onChange={(e) => setIdea(e.target.value)}
            rows={3}
            maxLength={120}
            placeholder="Amma and Nanna's 25th anniversary…  or  Riya's first birthday"
            className="w-full resize-none bg-transparent text-lg placeholder:text-slate/70 focus:outline-none"
          />
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <select
              aria-label="Occasion"
              value={occasion}
              onChange={(e) => setPicked(e.target.value)}
              className="rounded-full bg-white/10 px-3 py-1.5 text-sm focus:outline-none"
            >
              <option value="">Occasion</option>
              {data?.occasions.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name.en}
                </option>
              ))}
            </select>
            <select
              aria-label="Language"
              value={lang}
              onChange={(e) => setLang(e.target.value)}
              className="rounded-full bg-white/10 px-3 py-1.5 text-sm focus:outline-none"
            >
              {singles.map((code) => (
                <option key={code} value={code}>
                  {code === "en" ? "English" : `${names[code]} + English`}
                </option>
              ))}
            </select>
            <button
              type="button"
              aria-pressed={voice}
              onClick={() => setVoice(!voice)}
              className={`rounded-full px-3 py-1.5 text-sm ${voice ? "bg-marigold/25 text-ink" : "bg-white/10 text-slate"}`}
            >
              {voice ? "Spoken greeting on" : "Spoken greeting off"}
            </button>
            <button
              type="submit"
              className="ml-auto rounded-full bg-peacock px-5 py-2 font-bold text-paper hover:bg-peacock-dark"
            >
              Add photos
            </button>
          </div>
        </form>
        <p className="mt-3 text-sm text-slate">
          Next: add 2–10 photos. You'll get two free previews, then choose one for the full film.
        </p>
      </section>

      {data && (
        <section className="mt-16">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold">Occasions</h2>
            <div className="flex gap-2">
              <button
                onClick={() => scroll(-1)}
                aria-label="Scroll left"
                className="glass grid h-8 w-8 place-items-center rounded-full"
              >
                ‹
              </button>
              <button
                onClick={() => scroll(1)}
                aria-label="Scroll right"
                className="glass grid h-8 w-8 place-items-center rounded-full"
              >
                ›
              </button>
            </div>
          </div>
          <ul
            ref={row}
            className="mt-4 flex snap-x gap-4 overflow-x-auto pb-3 [scrollbar-width:none]"
          >
            {data.occasions.map((o) => {
              const [a, b] = ART[o.id] ?? ["#f07a5f", "#6b4e9b"];
              const local = lang !== "en" ? (o.title as Record<string, string>)[lang] : o.title.hi;
              return (
                <li key={o.id} className="snap-start shrink-0">
                  <Link
                    to={`/create?occasion=${o.id}&language=${lang === "en" ? "en" : `${lang}+en`}`}
                    className="group relative flex h-64 w-48 flex-col justify-end overflow-hidden rounded-2xl p-4 ring-1 ring-white/10 hover:ring-marigold/60"
                    style={{
                      background: `radial-gradient(120% 80% at 30% 10%, ${a}, transparent 70%), linear-gradient(160deg, ${a}, ${b})`,
                    }}
                  >
                    <span className="absolute left-3 top-3 rounded-full bg-black/35 px-2.5 py-0.5 text-xs">
                      {o.name.en}
                    </span>
                    <span className="text-2xl font-extrabold leading-tight drop-shadow">
                      {local}
                    </span>
                    <span className="mt-1 text-sm text-ink/85">{o.title.en}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </div>
  );
}
