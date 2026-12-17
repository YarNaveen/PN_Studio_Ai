import { Link } from "react-router-dom";
import { useTemplates } from "../api/useTemplates";
import { Bilingual } from "../components/ui";

export default function Home() {
  const { data } = useTemplates();
  return (
    <div>
      <section className="max-w-3xl">
        <h1 className="text-5xl sm:text-6xl font-extrabold leading-[1.05] tracking-tight">
          Your family photos, as a short film.
        </h1>
        <p lang="hi" className="mt-3 text-3xl sm:text-4xl font-bold text-peacock leading-tight">
          आपकी यादें, एक छोटी फ़िल्म में।
        </p>
        <p className="mt-6 text-lg text-slate max-w-xl leading-relaxed">
          Add 2 to 10 photos and pick the occasion. You get two quick previews to choose from, then
          the full film with music, titles in English or Hindi, and gentle motion. Faces stay
          exactly as they are.
        </p>
        <Link
          to="/create"
          className="mt-8 inline-block rounded-lg bg-peacock px-7 py-3.5 text-lg font-bold text-paper hover:bg-peacock-dark"
        >
          Make a film
        </Link>
      </section>

      {data && (
        <section className="mt-16">
          <h2 className="text-xl font-bold">Made for the days you want to remember</h2>
          <ul className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-x-10 gap-y-2 text-xl font-bold">
            {data.occasions.map((o) => (
              <li key={o.id} className="border-b border-mist py-2">
                <Link to={`/create?occasion=${o.id}`} className="hover:text-peacock">
                  <Bilingual en={o.name.en} hi={o.name.hi} />
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
