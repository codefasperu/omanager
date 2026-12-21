"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import DeployKeys from "./deploy-keys";

type Repository = { repository: string; branch: string };
type Deployment = { port: number; status: "queued" | "running" | "ready" | "failed" | "interrupted" | "stopped"; stage: string };
type Project = {
  id: string;
  name: string;
  odoo_version: string;
  postgres_version: string;
  repositories: Repository[];
  deployment: Deployment | null;
};

const inputClass = "mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none";

export default function ProjectDrafts() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [odooVersion, setOdooVersion] = useState("19.0");
  const [postgresVersion, setPostgresVersion] = useState("16");
  const [repositories, setRepositories] = useState<Repository[]>([]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [deployingId, setDeployingId] = useState<string | null>(null);
  const [port, setPort] = useState("8100");
  const [masterPassword, setMasterPassword] = useState("");
  const [odooConfig, setOdooConfig] = useState("[options]\n");

  const loadProjects = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const response = await fetch("/api/projects", { cache: "no-store" });
      if (!response.ok) {
        setError(response.status === 401 ? "La sesión ha caducado. Vuelve a iniciar sesión." : "No se pudieron cargar los proyectos o no tienes permiso.");
        return;
      }
      setProjects((await response.json()) as Project[]);
    } catch {
      setError("No se pudo conectar con el servidor.");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProjects();
    const timer = window.setInterval(() => { void loadProjects(true); }, 5000);
    return () => window.clearInterval(timer);
  }, [loadProjects]);

  function resetForm() {
    setShowForm(false);
    setEditingId(null);
    setName("");
    setOdooVersion("19.0");
    setPostgresVersion("16");
    setRepositories([]);
  }

  function editProject(project: Project) {
    setEditingId(project.id);
    setName(project.name);
    setOdooVersion(project.odoo_version);
    setPostgresVersion(project.postgres_version);
    setRepositories(project.repositories.map((repo) => ({ ...repo })));
    setDeployingId(null);
    setShowForm(true);
  }

  async function saveProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const response = await fetch(editingId ? `/api/projects/${editingId}` : "/api/projects", {
        method: editingId ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, odoo_version: odooVersion, postgres_version: postgresVersion, repositories }),
      });
      if (!response.ok) {
        setError(response.status === 422 ? "Revisa las versiones, los repositorios y las ramas." : response.status === 401 ? "La sesión ha caducado. Vuelve a iniciar sesión." : "No se pudo guardar el borrador.");
        return;
      }
      resetForm();
      await loadProjects();
    } catch {
      setError("No se pudo conectar con el servidor.");
    } finally {
      setSaving(false);
    }
  }

  async function deployProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!deployingId) return;
    setSaving(true);
    setError("");
    try {
      const response = await fetch(`/api/projects/${deployingId}/deploy`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ port: Number(port), master_password: masterPassword, odoo_config: odooConfig }),
      });
      if (!response.ok) {
        const body: { detail?: unknown } = await response.json();
        setError(typeof body.detail === "string" ? body.detail : "Revisa el puerto, la contraseña maestra y la configuración.");
        return;
      }
      setDeployingId(null);
      setMasterPassword("");
      setOdooConfig("[options]\n");
      await loadProjects();
    } catch {
      setError("No se pudo conectar con el servidor.");
    } finally {
      setSaving(false);
    }
  }

  function updateRepository(index: number, field: keyof Repository, value: string) {
    setRepositories((items) => items.map((item, position) => position === index ? { ...item, [field]: value } : item));
  }

  return (
    <section>
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div><p className="text-sm text-slate-500">Espacio de trabajo / Proyectos</p><h1 className="mt-2 text-3xl font-semibold text-white">Proyectos</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">Guarda la configuración inicial de tus proyectos Odoo.</p></div>
        <button onClick={() => { if (showForm) resetForm(); else { resetForm(); setShowForm(true); setDeployingId(null); } }} className="rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950">{showForm ? "Cancelar" : "Nuevo proyecto"}</button>
      </div>
      <p className="mt-6 rounded-xl border border-cyan-900 bg-cyan-950/25 p-4 text-sm leading-6 text-slate-300">Guarda un proyecto y después inicia su despliegue. Por ahora se admiten Odoo 19, PostgreSQL 16 y repositorios públicos HTTPS. El acceso es solo local.</p>
      {error && <div role="alert" className="mt-5 rounded-lg border border-rose-900 bg-rose-950/30 p-4 text-sm text-rose-300">{error} <button type="button" onClick={() => { setError(""); void loadProjects(); }} className="underline">Reintentar</button></div>}
      {showForm && (
        <form onSubmit={saveProject} className="mt-6 space-y-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="text-lg font-semibold text-white">{editingId ? "Editar proyecto" : "Configuración del proyecto"}</h2>
          <label className="block text-sm text-slate-300">Nombre del proyecto<input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} maxLength={100} required /></label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm text-slate-300">Versión de Odoo<input className={inputClass} value={odooVersion} onChange={(e) => setOdooVersion(e.target.value)} pattern="[0-9]{1,2}\.0" required /></label>
            <label className="block text-sm text-slate-300">Versión de PostgreSQL<input className={inputClass} value={postgresVersion} onChange={(e) => setPostgresVersion(e.target.value)} pattern="[0-9]{1,2}" required /></label>
          </div>
          <div><h3 className="text-sm font-semibold text-white">Repositorios de addons</h3><p className="mt-1 text-xs text-slate-400">Introduce la URL HTTPS pública de GitHub, GitLab u otro servidor público. No incluyas contraseñas ni claves. OManager añadirá las rutas de addons automáticamente.</p></div>
          {repositories.map((item, index) => (
            <div key={index} className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
              <label className="text-sm text-slate-300">URL del repositorio {index + 1}<input className={inputClass} placeholder="https://github.com/OCA/web.git" value={item.repository} onChange={(e) => updateRepository(index, "repository", e.target.value)} maxLength={2048} required /></label>
              <label className="text-sm text-slate-300">Rama {index + 1}<input className={inputClass} placeholder="19.0" value={item.branch} onChange={(e) => updateRepository(index, "branch", e.target.value)} maxLength={100} required /></label>
              <button type="button" onClick={() => setRepositories((items) => items.filter((_, position) => position !== index))} className="rounded-lg border border-slate-700 px-3 py-2.5 text-sm text-slate-300">Quitar</button>
            </div>
          ))}
          <div className="flex flex-wrap gap-3"><button type="button" disabled={repositories.length >= 30} onClick={() => setRepositories((items) => [...items, { repository: "", branch: odooVersion }])} className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 disabled:opacity-50">Añadir repositorio</button><button type="submit" disabled={saving} className="rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-50">{saving ? "Guardando…" : "Guardar proyecto"}</button></div>
        </form>
      )}
      {deployingId && (
        <form onSubmit={deployProject} className="mt-6 space-y-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
          <h2 className="text-lg font-semibold text-white">Desplegar {projects.find((item) => item.id === deployingId)?.name}</h2>
          <p className="text-sm text-slate-400">Se crearán contenedores y volúmenes nuevos. En caso de fallo pueden quedar recursos parciales que requieren revisión manual.</p>
          <label className="block text-sm text-slate-300">Puerto local de Odoo<input type="number" min={1024} max={65535} className={inputClass} value={port} onChange={(e) => setPort(e.target.value)} required /></label>
          <label className="block text-sm text-slate-300">Contraseña maestra de Odoo<input type="password" autoComplete="new-password" minLength={14} maxLength={256} className={inputClass} value={masterPassword} onChange={(e) => setMasterPassword(e.target.value)} required /><span className="mt-1 block text-xs text-slate-400">Guárdala de forma segura: la necesitarás para administrar bases de datos.</span></label>
          <label className="block text-sm text-slate-300">odoo.conf<textarea className={`${inputClass} min-h-40 font-mono`} value={odooConfig} onChange={(e) => setOdooConfig(e.target.value)} maxLength={10000} required /><span className="mt-1 block text-xs text-slate-400">Usa la sección [options], sin contraseñas. OManager configura conexión, addons, puerto y contraseña maestra.</span></label>
          <div className="flex gap-3"><button disabled={saving} className="rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-50">{saving ? "Iniciando…" : "Crear entorno"}</button><button type="button" onClick={() => { setDeployingId(null); setMasterPassword(""); }} className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200">Cancelar</button></div>
        </form>
      )}
      <h2 className="mt-8 text-lg font-semibold text-white">Proyectos guardados</h2>
      {loading ? <p className="mt-4 text-sm text-slate-400">Cargando proyectos…</p> : !error && projects.length === 0 ? <p className="mt-4 text-sm text-slate-400">Todavía no hay borradores guardados.</p> : (
        <div className="mt-4 grid gap-4 md:grid-cols-2">{projects.map((project) => <article key={project.id} className="rounded-xl border border-slate-800 bg-slate-900/60 p-5"><div className="flex items-center justify-between gap-2"><h3 className="font-semibold text-white">{project.name}</h3><span className="rounded-full bg-slate-800 px-2 py-1 text-xs text-slate-300">{project.deployment ? ({ queued: "En espera", running: "En progreso", ready: "Disponible", failed: "Error", interrupted: "Interrumpido", stopped: "Sin conexión" } as const)[project.deployment.status] : "Borrador"}</span></div><p className="mt-2 text-sm text-slate-400">Odoo {project.odoo_version} · PostgreSQL {project.postgres_version}</p>{project.repositories.length > 0 && <ul className="mt-3 space-y-1 text-xs text-slate-400">{project.repositories.map((repo, index) => <li key={index}>{repo.repository} — {repo.branch}</li>)}</ul>}{project.deployment ? <div className="mt-4 text-sm text-slate-300"><p role="status">{project.deployment.stage}</p><p className="mt-1 text-xs text-slate-400">Puerto local: {project.deployment.port}</p>{project.deployment.status === "ready" && <a className="mt-3 inline-block text-cyan-300 underline" href={`http://localhost:${project.deployment.port}`} target="_blank" rel="noreferrer">Abrir Odoo</a>}</div> : <div className="mt-4 flex gap-3"><button type="button" onClick={() => editProject(project)} className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200">Editar</button><button type="button" onClick={() => { resetForm(); setDeployingId(project.id); setMasterPassword(""); }} className="rounded-lg bg-cyan-400 px-3 py-2 text-sm font-semibold text-slate-950">Desplegar</button></div>}</article>)}</div>
      )}
      <DeployKeys />
    </section>
  );
}
