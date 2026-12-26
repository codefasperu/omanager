"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import type { ReactNode } from "react";
import { useAuth } from "./auth-context";

type IconName = "grid" | "folder" | "layers";

function Icon({ name, className = "h-5 w-5" }: { name: IconName; className?: string }) {
  const paths: Record<IconName, ReactNode> = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
    folder: <path d="M3 6.5A2.5 2.5 0 0 1 5.5 4H9l2 2h7.5A2.5 2.5 0 0 1 21 8.5v9a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z" />,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5zM3 12l9 5 9-5M3 16l9 5 9-5" /></>,
  };
  return <svg aria-hidden="true" className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>;
}

function LoadingPage() {
  return <main className="grid min-h-screen place-items-center text-sm text-slate-400" aria-live="polite">Verificando sesión…</main>;
}

export default function Dashboard({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { status, user, error, logout, retrySession } = useAuth();
  const isHome = pathname === "/";
  const projectMatch = pathname.match(/^\/projects\/([^/]+)(?:\/testing)?\/?$/);
  const projectId = projectMatch?.[1] ? decodeURIComponent(projectMatch[1]) : null;
  const isTesting = Boolean(projectMatch?.[0].endsWith("/testing"));
  const projectPath = projectId ? `/projects/${encodeURIComponent(projectId)}` : "";

  useEffect(() => {
    if (status === "signed_out" && !isHome) router.replace("/");
  }, [isHome, router, status]);

  if (status === "loading") return <LoadingPage />;

  if (status === "unavailable") {
    return (
      <main className="grid min-h-screen place-items-center px-6">
        <section className="max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 text-center shadow-2xl">
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-cyan-400">OManager</p>
          <h1 className="mt-4 text-2xl font-semibold text-white">Servicio temporalmente no disponible</h1>
          <p className="mt-3 text-sm leading-6 text-slate-400">{error}</p>
          <button className="mt-6 rounded-lg bg-cyan-400 px-4 py-2 font-semibold text-slate-950 hover:bg-cyan-300" onClick={retrySession}>Reintentar</button>
        </section>
      </main>
    );
  }

  if (status === "signed_out") return isHome ? children : <LoadingPage />;
  if (!user) return <LoadingPage />;

  const isProject = projectId !== null;
  const isProjects = pathname === "/projects" || isProject;

  return (
    <main className="min-h-screen bg-[#080e1a] text-slate-200 lg:flex">
      <aside className="border-b border-slate-800 bg-[#0b1321] lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-3 px-6 py-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-400 text-slate-950"><Icon name="layers" className="h-6 w-6" /></div>
          <div><p className="font-semibold tracking-tight text-white">O<span className="text-cyan-400">Manager</span></p><p className="text-xs text-slate-500">{isProject ? "Proyecto" : "Administración de Odoo"}</p></div>
        </div>
        {isProject ? (
          <>
            <Link href="/projects" className="mx-3 mb-3 rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800 hover:text-white">← Proyectos</Link>
            <nav aria-label="Navegación del proyecto" className="flex gap-1 overflow-x-auto px-3 pb-4 lg:flex-col">
              <Link href={projectPath} aria-current={!isTesting ? "page" : undefined} className={`flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${!isTesting ? "bg-cyan-400/10 text-cyan-300" : "text-slate-400 hover:bg-slate-800 hover:text-white"}`}>Producción</Link>
              <Link href={`${projectPath}/testing`} aria-current={isTesting ? "page" : undefined} className={`flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${isTesting ? "bg-cyan-400/10 text-cyan-300" : "text-slate-400 hover:bg-slate-800 hover:text-white"}`}>Bases de prueba</Link>
            </nav>
          </>
        ) : (
          <nav aria-label="Navegación principal" className="flex gap-1 overflow-x-auto px-3 pb-4 lg:flex-col">
            <Link href="/" aria-current={isHome ? "page" : undefined} className={`flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${isHome ? "bg-cyan-400/10 text-cyan-300" : "text-slate-400 hover:bg-slate-800 hover:text-white"}`}>
              <Icon name="grid" className="h-[18px] w-[18px]" />Resumen
            </Link>
            <Link href="/projects" aria-current={pathname === "/projects" ? "page" : undefined} className={`flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${pathname === "/projects" ? "bg-cyan-400/10 text-cyan-300" : "text-slate-400 hover:bg-slate-800 hover:text-white"}`}>
              <Icon name="folder" className="h-[18px] w-[18px]" />Proyectos
            </Link>
          </nav>
        )}
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex min-h-[73px] items-center justify-between gap-4 border-b border-slate-800 px-5 sm:px-8 lg:px-10">
          <div><p className="text-sm font-medium text-slate-200">OManager</p><p className="mt-0.5 text-xs text-slate-500">{isProject ? (isTesting ? "Bases de prueba" : "Producción") : isHome ? "Resumen" : "Proyectos"}</p></div>
          <div className="flex items-center gap-4"><div className="hidden text-right sm:block"><p className="text-sm text-slate-200">{user.email}</p><p className="text-xs capitalize text-slate-500">{user.role.replaceAll("_", " ")}</p></div><button onClick={() => void logout()} className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 hover:border-slate-500 hover:text-white">Cerrar sesión</button></div>
        </header>
        {error && <p className="fixed bottom-4 right-4 z-10 rounded-lg bg-slate-900 p-4 text-sm text-rose-300" role="alert">{error}</p>}
        <div className="mx-auto max-w-7xl px-5 py-7 sm:px-8 lg:px-10 lg:py-9">{children}</div>
      </div>
    </main>
  );
}
