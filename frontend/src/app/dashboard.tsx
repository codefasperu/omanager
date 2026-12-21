"use client";

import { useState } from "react";
import ProjectDrafts from "./project-drafts";

type Section = "resumen" | "proyectos" | "instancias" | "bases";
type IconName = "grid" | "folder" | "server" | "database" | "plus" | "arrow" | "lock" | "layers";

const sections: { id: Section; label: string; icon: IconName }[] = [
  { id: "resumen", label: "Resumen", icon: "grid" },
  { id: "proyectos", label: "Proyectos", icon: "folder" },
  { id: "instancias", label: "Instancias", icon: "server" },
  { id: "bases", label: "Bases de datos", icon: "database" },
];

const details: Record<Exclude<Section, "resumen">, { title: string; description: string; action: string; icon: IconName }> = {
  proyectos: {
    title: "Proyectos",
    description: "Organiza las instalaciones y los entornos de tus clientes en un solo lugar.",
    action: "Crear proyecto",
    icon: "folder",
  },
  instancias: {
    title: "Instancias",
    description: "Aquí podrás administrar instalaciones Odoo y PostgreSQL creadas desde Manager.",
    action: "Crear instancia",
    icon: "server",
  },
  bases: {
    title: "Bases de datos",
    description: "Aquí podrás consultar las bases asociadas a tus instancias administradas.",
    action: "Crear base de datos",
    icon: "database",
  },
};

function Icon({ name, className = "h-5 w-5" }: { name: IconName; className?: string }) {
  const paths: Record<IconName, React.ReactNode> = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
    folder: <path d="M3 6.5A2.5 2.5 0 0 1 5.5 4H9l2 2h7.5A2.5 2.5 0 0 1 21 8.5v9a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5z" />,
    server: <><rect x="3" y="4" width="18" height="7" rx="2" /><rect x="3" y="13" width="18" height="7" rx="2" /><path d="M7 7.5h.01M7 16.5h.01M11 7.5h6M11 16.5h6" /></>,
    database: <><ellipse cx="12" cy="5.5" rx="8" ry="3" /><path d="M4 5.5v6c0 1.65 3.58 3 8 3s8-1.35 8-3v-6M4 11.5v6c0 1.65 3.58 3 8 3s8-1.35 8-3v-6" /></>,
    plus: <path d="M12 5v14M5 12h14" />,
    arrow: <path d="M5 12h14m-6-6 6 6-6 6" />,
    lock: <><rect x="5" y="10" width="14" height="11" rx="2" /><path d="M8 10V7a4 4 0 1 1 8 0v3M12 14v3" /></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5zM3 12l9 5 9-5M3 16l9 5 9-5" /></>,
  };
  return <svg aria-hidden="true" className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>;
}

function DisabledAction({ label }: { label: string }) {
  return (
    <button disabled title="Disponible en una próxima etapa" className="inline-flex cursor-not-allowed items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2.5 text-sm font-medium text-slate-400">
      <Icon name="plus" className="h-4 w-4" /> {label}
    </button>
  );
}

function EmptySection({ section }: { section: Exclude<Section, "resumen"> }) {
  const item = details[section];
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div><p className="text-sm text-slate-500">Espacio de trabajo / {item.title}</p><h1 className="mt-2 text-3xl font-semibold tracking-tight text-white">{item.title}</h1><p className="mt-2 max-w-xl text-sm leading-6 text-slate-400">{item.description}</p></div>
        <DisabledAction label={item.action} />
      </div>
      <div className="mt-8 rounded-2xl border border-dashed border-slate-700 bg-slate-900/40 px-6 py-20 text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-slate-700 bg-slate-800 text-cyan-300"><Icon name={item.icon} className="h-6 w-6" /></div>
        <h2 className="mt-5 text-lg font-semibold text-slate-100">Disponible próximamente</h2>
        <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-400">Esta sección es una vista preliminar. La creación y consulta de recursos todavía no están disponibles.</p>
      </div>
    </>
  );
}

export default function Dashboard({ email, role, onLogout }: { email: string; role: string; onLogout: () => void }) {
  const [section, setSection] = useState<Section>("resumen");
  return (
    <main className="min-h-screen bg-[#080e1a] text-slate-200 lg:flex">
      <aside className="border-b border-slate-800 bg-[#0b1321] lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-3 px-6 py-6">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-cyan-400 text-slate-950"><Icon name="layers" className="h-6 w-6" /></div>
          <div><p className="font-semibold tracking-tight text-white">O<span className="text-cyan-400">Manager</span></p><p className="text-xs text-slate-500">Tu espacio de trabajo</p></div>
        </div>
        <p className="hidden px-6 pt-5 text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-500 lg:block">General</p>
        <nav aria-label="Navegación principal" className="flex gap-1 overflow-x-auto px-3 pb-4 lg:mt-3 lg:flex-col">
          {sections.map((item) => (
            <button key={item.id} onClick={() => setSection(item.id)} aria-current={section === item.id ? "page" : undefined} className={`flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition ${section === item.id ? "bg-cyan-400/10 text-cyan-300" : "text-slate-400 hover:bg-slate-800 hover:text-white"}`}>
              <Icon name={item.icon} className="h-[18px] w-[18px]" />{item.label}
            </button>
          ))}
        </nav>
        <div className="mt-auto hidden px-6 pb-6 lg:block"><div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4"><p className="text-xs font-semibold text-slate-300">Versión inicial</p><p className="mt-2 text-xs leading-5 text-slate-500">Los despliegues nuevos se gestionan desde Proyectos.</p></div></div>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex min-h-[73px] items-center justify-between gap-4 border-b border-slate-800 px-5 sm:px-8 lg:px-10">
          <div><p className="text-sm font-medium text-slate-200">Panel de administración</p><p className="mt-0.5 text-xs text-slate-500">Odoo</p></div>
          <div className="flex items-center gap-4"><div className="hidden text-right sm:block"><p className="text-sm text-slate-200">{email}</p><p className="text-xs capitalize text-slate-500">{role.replaceAll("_", " ")}</p></div><button onClick={onLogout} className="rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-300 hover:border-slate-500 hover:text-white">Cerrar sesión</button></div>
        </header>
        <div className="mx-auto max-w-7xl px-5 py-9 sm:px-8 lg:px-10 lg:py-12">
          {section === "resumen" ? (
            <>
              <div className="flex flex-wrap items-start justify-between gap-5">
                <div><p className="text-sm text-slate-500">Espacio de trabajo / Resumen</p><h1 className="mt-2 text-3xl font-semibold tracking-tight text-white sm:text-4xl">Tu infraestructura Odoo, <span className="text-cyan-400">en un solo lugar.</span></h1><p className="mt-3 max-w-2xl text-sm leading-6 text-slate-400">Un espacio para organizar proyectos, instancias y bases de datos. Estamos preparando las herramientas para administrarlos desde aquí.</p></div>
                <button onClick={() => setSection("proyectos")} className="rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950">Ir a proyectos</button>
              </div>
              <div className="mt-9 flex items-start gap-3 rounded-xl border border-cyan-900/70 bg-cyan-950/25 p-4"><Icon name="lock" className="mt-0.5 h-5 w-5 shrink-0 text-cyan-400" /><div><p className="text-sm font-semibold text-cyan-100">Despliegue inicial</p><p className="mt-1 text-sm leading-6 text-slate-400">Crea entornos nuevos desde Proyectos. Las herramientas de bases de datos, backups y dominios siguen pendientes.</p></div></div>
              <section className="mt-10"><div className="flex items-end justify-between"><div><p className="text-xs font-semibold uppercase tracking-[0.16em] text-cyan-400">Espacio de trabajo</p><h2 className="mt-2 text-xl font-semibold text-white">Todo comienza aquí</h2><p className="mt-1 text-sm text-slate-500">Explora las secciones que formarán tu panel.</p></div></div>
                <div className="mt-5 grid gap-4 md:grid-cols-3">
                  {(Object.keys(details) as Exclude<Section, "resumen">[]).map((id) => {
                    const item = details[id];
                    return <button key={id} onClick={() => setSection(id)} className="group rounded-2xl border border-slate-800 bg-slate-900/60 p-5 text-left transition hover:border-slate-600 hover:bg-slate-900"><div className="flex items-center justify-between"><span className="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-700 bg-slate-800 text-cyan-300"><Icon name={item.icon} /></span><Icon name="arrow" className="h-4 w-4 text-slate-600 group-hover:text-cyan-300" /></div><h3 className="mt-6 font-semibold text-white">{item.title}</h3><p className="mt-2 min-h-12 text-sm leading-6 text-slate-400">{item.description}</p><span className="mt-5 inline-block text-xs font-medium text-slate-500">Vista preliminar</span></button>;
                  })}
                </div>
              </section>
              <section className="mt-10 rounded-2xl border border-slate-800 bg-slate-900/40 p-6"><p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500">Preparado para crecer</p><h2 className="mt-2 text-lg font-semibold text-white">Una plataforma, diferentes necesidades</h2><p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">El plan contempla varias bases compartiendo una instancia Odoo, así como instalaciones independientes para clientes que necesiten sus propios recursos y módulos.</p></section>
            </>
          ) : section === "proyectos" ? <ProjectDrafts /> : <EmptySection section={section} />}
        </div>
      </div>
    </main>
  );
}
