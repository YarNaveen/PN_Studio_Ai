import { NavLink, Outlet } from "react-router-dom";

const link = ({ isActive }: { isActive: boolean }) =>
  `px-1 py-1 text-[15px] border-b-2 ${
    isActive ? "border-marigold text-paper" : "border-transparent text-paper/75 hover:text-paper"
  }`;

export default function Layout() {
  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-peacock text-paper">
        <div className="mx-auto max-w-5xl px-5 h-14 flex items-center justify-between">
          <NavLink to="/" className="flex items-center gap-2 font-extrabold text-lg tracking-tight">
            <svg width="22" height="22" viewBox="0 0 32 32" aria-hidden="true">
              <rect width="32" height="32" rx="7" fill="#0a3b3f" />
              <path d="M12 9v14l11-7z" fill="#F0A202" />
            </svg>
            PN Studio
          </NavLink>
          <nav className="flex gap-5">
            <NavLink to="/create" className={link}>
              Create
            </NavLink>
            <NavLink to="/videos" className={link}>
              My videos
            </NavLink>
            <NavLink to="/admin" className={link}>
              Admin
            </NavLink>
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl px-5 py-10 flex-1">
        <Outlet />
      </main>
      <footer className="mx-auto w-full max-w-5xl px-5 py-6 text-sm text-slate">
        Faces in your photos are never changed. AI motion is made on our own computer with the
        open-source WanGP engine.
      </footer>
    </div>
  );
}
