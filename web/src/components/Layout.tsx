import { useState, type ReactNode } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation } from "react-router-dom";
import { useMe } from "../api/useMe";

function Icon({ d }: { d: string }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={d} />
    </svg>
  );
}

const ICONS = {
  home: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
  create: "M12 5v14M5 12h14",
  videos: "M4 6h16v12H4zM10 9.5v5l4.5-2.5z",
  credits: "M12 3l2.6 5.6L20 9.3l-4 4.1.9 5.6L12 16.4 7.1 19l.9-5.6-4-4.1 5.4-.7z",
  admin: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  film: "M4 5h16v14H4zM8 5v14M16 5v14M4 9h4M16 9h4M4 15h4M16 15h4",
  card: "M4 4h16v16H4zM4 15l5-5 4 4 3-3 4 4",
  voice: "M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5 11a7 7 0 0 0 14 0M12 18v3",
  text: "M4 6h16M4 12h10M4 18h7",
  story: "M3 5h7v6H3zM14 5h7v6h-7zM3 15h7v4H3zM14 15h7v4h-7z",
};

function SideLink({
  to,
  icon,
  children,
  end,
}: {
  to: string;
  icon: keyof typeof ICONS;
  children: ReactNode;
  end?: boolean;
}) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        `flex items-center gap-3 rounded-lg px-3 py-2 text-[15px] ${
          isActive ? "bg-white/10 text-ink" : "text-slate hover:bg-white/5 hover:text-ink"
        }`
      }
    >
      <Icon d={ICONS[icon]} />
      {children}
    </NavLink>
  );
}

function ToolLink({
  to,
  icon,
  children,
}: {
  to: string;
  icon: keyof typeof ICONS;
  children: ReactNode;
}) {
  return (
    <Link
      to={to}
      className="flex items-center gap-3 rounded-lg px-3 py-2 text-[15px] text-slate hover:bg-white/5 hover:text-ink"
    >
      <Icon d={ICONS[icon]} />
      {children}
    </Link>
  );
}

function Soon({ icon, children }: { icon: keyof typeof ICONS; children: ReactNode }) {
  return (
    <span
      className="flex items-center gap-3 px-3 py-2 text-[15px] text-slate/60"
      title="Coming in a later phase"
    >
      <Icon d={ICONS[icon]} />
      {children}
      <span className="ml-auto rounded-full border border-mist px-2 text-xs">Soon</span>
    </span>
  );
}

export default function Layout() {
  const { me, needsLogin, signOut } = useMe();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);

  if (needsLogin && pathname !== "/login" && pathname !== "/") {
    return <Navigate to={`/login?next=${encodeURIComponent(pathname)}`} replace />;
  }

  const initial = (me?.email ?? "G").slice(0, 1).toUpperCase();

  return (
    <div className="min-h-screen bg-paper text-ink md:flex">
      {/* Sidebar */}
      <aside
        className={`${open ? "flex" : "hidden"} md:flex fixed md:sticky inset-y-0 left-0 z-30 w-64 md:h-screen flex-col border-r border-white/5 bg-panel px-4 py-5`}
      >
        <Link
          to="/"
          className="flex items-center gap-2.5 px-2 text-lg font-extrabold tracking-tight"
          onClick={() => setOpen(false)}
        >
          <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true">
            <defs>
              <linearGradient id="pn-g" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stopColor="#F0A202" />
                <stop offset="1" stopColor="#F07A5F" />
              </linearGradient>
            </defs>
            <rect width="32" height="32" rx="8" fill="url(#pn-g)" />
            <path d="M12.5 9.5v13l10-6.5z" fill="#0E0B0C" />
          </svg>
          PN Studio
        </Link>

        <nav className="mt-7 grid gap-0.5" onClick={() => setOpen(false)}>
          <SideLink to="/" icon="home" end>
            Home
          </SideLink>
          <SideLink to="/cinematic" icon="film">
            Cinematic
          </SideLink>
          <SideLink to="/create" icon="create">
            Create
          </SideLink>
          <SideLink to="/videos" icon="videos">
            My videos
          </SideLink>
          <SideLink to="/credits" icon="credits">
            Credits
          </SideLink>
          {me?.is_admin && (
            <SideLink to="/admin" icon="admin">
              Admin
            </SideLink>
          )}
        </nav>

        <p className="mt-7 px-3 text-sm text-slate/70">Tools</p>
        <nav className="mt-1 grid gap-0.5" onClick={() => setOpen(false)}>
          <ToolLink to="/create" icon="film">
            Photos to film
          </ToolLink>
          <ToolLink to="/create?voice=1" icon="voice">
            Spoken greeting
          </ToolLink>
          <ToolLink to="/create?card=1" icon="card">
            Greeting card
          </ToolLink>
          <ToolLink to="/cinematic" icon="text">
            Cinematic video
          </ToolLink>
          <ToolLink to="/talking" icon="voice">
            Talking photo
          </ToolLink>
          <Soon icon="story">Storyboard</Soon>
        </nav>

        <div className="mt-auto rounded-xl bg-white/5 p-3 flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-full bg-gradient-to-br from-marigold to-peacock font-bold text-paper">
            {initial}
          </span>
          <span className="min-w-0 text-sm">
            <span className="block truncate font-medium">{me?.logged_in ? me.email : "Guest"}</span>
            <span className="block text-slate">{me ? `${me.credits} credits` : ""}</span>
          </span>
          {me?.logged_in ? (
            <button onClick={signOut} className="ml-auto text-sm text-slate hover:text-ink">
              Log out
            </button>
          ) : (
            <Link to="/login" className="ml-auto text-sm text-slate hover:text-ink">
              Log in
            </Link>
          )}
        </div>
      </aside>
      {open && (
        <button
          aria-label="Close menu"
          className="fixed inset-0 z-20 bg-black/60 md:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Main */}
      <div className="relative flex-1 min-w-0">
        <div
          className="studio-glow pointer-events-none absolute inset-x-0 top-0 h-[560px]"
          aria-hidden="true"
        />
        <header className="relative z-10 flex items-center gap-3 px-5 sm:px-8 py-4">
          <button
            className="md:hidden rounded-lg glass px-3 py-2"
            onClick={() => setOpen(true)}
            aria-label="Open menu"
          >
            <Icon d="M4 7h16M4 12h16M4 17h16" />
          </button>
          <Link
            to="/videos"
            className="glass hidden sm:flex items-center gap-2 rounded-full px-4 py-1.5 text-sm text-slate w-64 hover:text-ink"
          >
            <Icon d="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-5-5" />
            Find my videos
          </Link>
          <div className="ml-auto flex items-center gap-3">
            {me && (
              <Link
                to="/credits"
                className="glass rounded-full px-4 py-1.5 text-sm font-medium hover:bg-white/10"
              >
                {me.credits} credits
              </Link>
            )}
            <Link
              to="/create"
              className="rounded-full bg-peacock px-4 py-1.5 text-sm font-bold text-paper hover:bg-peacock-dark"
            >
              New film
            </Link>
          </div>
        </header>
        <main className="relative z-10 mx-auto w-full max-w-6xl px-5 sm:px-8 pb-16">
          <Outlet />
        </main>
        <footer className="relative z-10 mx-auto max-w-6xl px-5 sm:px-8 pb-8 text-sm text-slate">
          Faces in your photos are never changed. AI motion is made on our own computer with
          open-source models.
        </footer>
      </div>
    </div>
  );
}
