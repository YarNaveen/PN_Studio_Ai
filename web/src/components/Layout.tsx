import { Link, NavLink, Navigate, Outlet, useLocation } from "react-router-dom";
import { useMe } from "../api/useMe";

const link = ({ isActive }: { isActive: boolean }) =>
  `px-1 py-1 text-[15px] border-b-2 ${
    isActive ? "border-marigold text-paper" : "border-transparent text-paper/75 hover:text-paper"
  }`;

export default function Layout() {
  const { me, needsLogin, signOut } = useMe();
  const { pathname } = useLocation();

  if (needsLogin && pathname !== "/login" && pathname !== "/") {
    return <Navigate to={`/login?next=${encodeURIComponent(pathname)}`} replace />;
  }

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-peacock text-paper">
        <div className="mx-auto max-w-5xl px-5 min-h-14 py-2 flex flex-wrap items-center justify-between gap-x-6 gap-y-1">
          <NavLink to="/" className="flex items-center gap-2 font-extrabold text-lg tracking-tight">
            <svg width="22" height="22" viewBox="0 0 32 32" aria-hidden="true">
              <rect width="32" height="32" rx="7" fill="#0a3b3f" />
              <path d="M12 9v14l11-7z" fill="#F0A202" />
            </svg>
            PN Studio
          </NavLink>
          <nav className="flex flex-wrap items-center gap-x-5 gap-y-1">
            <NavLink to="/create" className={link}>
              Create
            </NavLink>
            <NavLink to="/videos" className={link}>
              My videos
            </NavLink>
            {me?.is_admin && (
              <NavLink to="/admin" className={link}>
                Admin
              </NavLink>
            )}
            {me && (
              <NavLink to="/credits" className={link} title="Credits for AI motion">
                {me.credits} credits
              </NavLink>
            )}
            {me?.logged_in ? (
              <button
                onClick={signOut}
                className="text-[15px] text-paper/75 hover:text-paper"
                title={me.email ?? ""}
              >
                Log out
              </button>
            ) : (
              <NavLink to="/login" className={link}>
                Log in
              </NavLink>
            )}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl px-5 py-10 flex-1">
        <Outlet />
      </main>
      <footer className="mx-auto w-full max-w-5xl px-5 py-6 text-sm text-slate">
        Faces in your photos are never changed. AI motion is made on our own computer with the
        open-source WanGP engine.{" "}
        {me && !me.logged_in && (
          <Link to="/login?new=1" className="underline">
            Create a free account
          </Link>
        )}
      </footer>
    </div>
  );
}
