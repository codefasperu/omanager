"use client";

import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useRouter } from "next/navigation";

type Repository = { repository: string; branch: string };
type Deployment = {
  port: number;
  status: "queued" | "running" | "ready" | "failed" | "interrupted" | "stopped";
  stage: string;
  sso_bridge_status: "pending" | "ready" | "failed";
  sso_bridge_version: number;
  sso_bridge_error: string | null;
};
type Project = {
  id: string;
  name: string;
  odoo_version: string;
  postgres_version: string;
  repositories: Repository[];
  deployment: Deployment | null;
};
type ProjectSection = "production" | "testing";
type OdooDatabaseUser = { id: number; name: string; login: string };
type DatabaseOperation = {
  id: string;
  kind: "list" | "create" | "users";
  status: "queued" | "running" | "completed" | "failed";
  database_name: string | null;
  databases: string[] | null;
  users: OdooDatabaseUser[] | null;
  error: string | null;
};
type ProjectDraftsProps = {
  mode: "list" | "detail";
  selectedProjectId: string | null;
  projectSection: ProjectSection;
};

const SSO_BRIDGE_VERSION = 2;
const inputClass = "mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none";
const deploymentLabels: Record<Deployment["status"], string> = {
  queued: "En espera",
  running: "Preparando",
  ready: "Disponible",
  failed: "Error",
  interrupted: "Interrumpido",
  stopped: "Detenido",
};

function waitForNextPoll(signal?: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const timer = window.setTimeout(() => {
      signal?.removeEventListener("abort", cancel);
      resolve();
    }, 1000);
    function cancel() {
      window.clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    }
    signal?.addEventListener("abort", cancel, { once: true });
  });
}

export default function ProjectDrafts({ mode, selectedProjectId, projectSection }: ProjectDraftsProps) {
  const router = useRouter();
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
  const [databases, setDatabases] = useState<string[]>([]);
  const [loadingDatabases, setLoadingDatabases] = useState(false);
  const [databaseError, setDatabaseError] = useState("");
  const [databaseSuccess, setDatabaseSuccess] = useState("");
  const [showDatabaseForm, setShowDatabaseForm] = useState(false);
  const [creatingDatabase, setCreatingDatabase] = useState(false);
  const [databaseName, setDatabaseName] = useState("");
  const [databaseAdminEmail, setDatabaseAdminEmail] = useState("");
  const [databaseAdminPassword, setDatabaseAdminPassword] = useState("");
  const [connectMenuDatabase, setConnectMenuDatabase] = useState<string | null>(null);
  const [userDialogDatabase, setUserDialogDatabase] = useState<string | null>(null);
  const [databaseUsers, setDatabaseUsers] = useState<OdooDatabaseUser[]>([]);
  const [selectedUserId, setSelectedUserId] = useState("");
  const [loadingUsers, setLoadingUsers] = useState(false);
  const [userDialogError, setUserDialogError] = useState("");
  const [connectingDatabase, setConnectingDatabase] = useState<string | null>(null);
  const [retryingSso, setRetryingSso] = useState(false);

  const loadProjects = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const response = await fetch("/api/projects", { cache: "no-store" });
      if (!response.ok) {
        setError(response.status === 401 ? "La sesión ha caducado. Vuelve a iniciar sesión." : "No se pudieron cargar los proyectos.");
        return;
      }
      setProjects((await response.json()) as Project[]);
      setError("");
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

  const selectedProject = projects.find((project) => project.id === selectedProjectId) ?? null;
  const bridge = selectedProject?.deployment;
  const ssoReady = bridge?.sso_bridge_status === "ready" && bridge.sso_bridge_version === SSO_BRIDGE_VERSION;
  const ssoPending = bridge?.sso_bridge_status === "pending" || (bridge?.sso_bridge_status === "ready" && bridge.sso_bridge_version < SSO_BRIDGE_VERSION);

  const waitForDatabaseOperation = useCallback(async (projectId: string, operation: DatabaseOperation, signal?: AbortSignal) => {
    let current = operation;
    while (current.status === "queued" || current.status === "running") {
      await waitForNextPoll(signal);
      const response = await fetch(`/api/projects/${projectId}/database-operations/${current.id}`, { cache: "no-store", signal });
      if (!response.ok) throw new Error("No se pudo consultar el estado de la operación.");
      current = (await response.json()) as DatabaseOperation;
    }
    if (current.status === "failed") throw new Error(current.error || "No se pudo completar la operación de base.");
    return current;
  }, []);

  const loadDatabases = useCallback(async (projectId: string, signal?: AbortSignal, force = false) => {
    setLoadingDatabases(true);
    setDatabaseError("");
    try {
      const response = await fetch(`/api/projects/${projectId}/databases${force ? "?refresh=true" : ""}`, { cache: "no-store", signal });
      if (!response.ok) throw new Error(response.status === 409 ? "La instancia no está disponible para consultar sus bases." : "No se pudieron consultar las bases del proyecto.");
      const operation = (await response.json()) as DatabaseOperation;
      const completed = await waitForDatabaseOperation(projectId, operation, signal);
      setDatabases(completed.databases ?? []);
    } catch (caught) {
      if (signal?.aborted) return;
      setDatabaseError(caught instanceof Error ? caught.message : "No se pudo conectar con el servidor.");
    } finally {
      if (!signal?.aborted) setLoadingDatabases(false);
    }
  }, [waitForDatabaseOperation]);

  useEffect(() => {
    if (mode !== "detail" || !selectedProject || selectedProject.deployment?.status !== "ready") {
      setDatabases([]);
      setLoadingDatabases(false);
      return;
    }
    const controller = new AbortController();
    void loadDatabases(selectedProject.id, controller.signal);
    return () => controller.abort();
  }, [loadDatabases, mode, selectedProject?.id, selectedProject?.deployment?.status]);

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
        setError(response.status === 422 ? "Revisa las versiones, las URL y las ramas." : response.status === 401 ? "La sesión ha caducado." : "No se pudo guardar el proyecto.");
        return;
      }
      const savedProject = (await response.json()) as Project;
      resetForm();
      await loadProjects();
      router.push(`/projects/${savedProject.id}`);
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

  async function createDatabase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedProject) return;
    setCreatingDatabase(true);
    setDatabaseError("");
    setDatabaseSuccess("");
    try {
      const response = await fetch(`/api/projects/${selectedProject.id}/databases`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: databaseName,
          admin_email: databaseAdminEmail,
          admin_password: databaseAdminPassword,
        }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: unknown };
        throw new Error(typeof body.detail === "string" ? body.detail : "No se pudo solicitar la creación de la base.");
      }
      const operation = (await response.json()) as DatabaseOperation;
      setDatabaseAdminPassword("");
      const completed = await waitForDatabaseOperation(selectedProject.id, operation);
      setDatabases(completed.databases ?? []);
      setDatabaseSuccess(`La base ${databaseName} está disponible.`);
      setDatabaseName("");
      setDatabaseAdminEmail("");
      setShowDatabaseForm(false);
    } catch (caught) {
      setDatabaseError(caught instanceof Error ? caught.message : "No se pudo conectar con el servidor.");
    } finally {
      setCreatingDatabase(false);
    }
  }

  async function openConnectAs(database: string) {
    if (!selectedProject) return;
    setConnectMenuDatabase(null);
    setUserDialogDatabase(database);
    setDatabaseUsers([]);
    setSelectedUserId("");
    setUserDialogError("");
    setLoadingUsers(true);
    try {
      const response = await fetch(
        `/api/projects/${selectedProject.id}/databases/${encodeURIComponent(database)}/users`,
        { cache: "no-store" },
      );
      if (!response.ok) throw new Error("No se pudieron consultar los usuarios activos de esta base.");
      const operation = (await response.json()) as DatabaseOperation;
      const completed = await waitForDatabaseOperation(selectedProject.id, operation);
      setDatabaseUsers(completed.users ?? []);
    } catch (caught) {
      setUserDialogError(caught instanceof Error ? caught.message : "No se pudo conectar con el servidor.");
    } finally {
      setLoadingUsers(false);
    }
  }

  async function openOdooConnection(database: string, userId: string) {
    if (!selectedProject?.deployment || !ssoReady) return;
    const popup = window.open("", "_blank");
    if (!popup) throw new Error("El navegador bloqueó la nueva pestaña. Permite ventanas emergentes para OManager.");
    popup.opener = null;

    try {
      const response = await fetch(
        `/api/projects/${selectedProject.id}/databases/${encodeURIComponent(database)}/connect`,
        {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: new URLSearchParams({ user_id: userId }),
          credentials: "same-origin",
          cache: "no-store",
        },
      );
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: unknown };
        throw new Error(typeof body.detail === "string" ? body.detail : "No se pudo iniciar sesión en Odoo.");
      }
      if (!response.headers.get("content-type")?.startsWith("text/html")) {
        throw new Error("La respuesta de conexión de Odoo no es válida.");
      }

      const responseDocument = new DOMParser().parseFromString(await response.text(), "text/html");
      const responseForm = responseDocument.querySelector<HTMLFormElement>("form#omanager-sso");
      const ticket = responseForm?.querySelector<HTMLInputElement>('input[name="ticket"]')?.value;
      const action = responseForm ? new URL(responseForm.action) : null;
      const expectedOrigin = `http://localhost:${selectedProject.deployment.port}`;
      if (
        !ticket ||
        ticket.length > 2048 ||
        !/^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(ticket) ||
        action?.origin !== expectedOrigin ||
        action.pathname !== "/omanager/sso"
      ) {
        throw new Error("No se pudo validar el enlace seguro de Odoo.");
      }
      if (popup.closed) return;

      const targetDocument = popup.document;
      const policy = targetDocument.createElement("meta");
      policy.httpEquiv = "Content-Security-Policy";
      policy.content = `default-src 'none'; form-action ${action.origin}; base-uri 'none'`;
      const referrer = targetDocument.createElement("meta");
      referrer.name = "referrer";
      referrer.content = "no-referrer";
      targetDocument.head.replaceChildren(policy, referrer);

      const form = targetDocument.createElement("form");
      form.method = "post";
      form.action = action.href;
      const ticketInput = targetDocument.createElement("input");
      ticketInput.type = "hidden";
      ticketInput.name = "ticket";
      ticketInput.value = ticket;
      form.append(ticketInput);
      targetDocument.body.replaceChildren(form);
      form.submit();
    } catch (caught) {
      popup.close();
      throw caught;
    }
  }

  async function connectAsAdministrator(database: string) {
    setConnectingDatabase(database);
    setDatabaseError("");
    try {
      await openOdooConnection(database, "2");
    } catch (caught) {
      setDatabaseError(caught instanceof Error ? caught.message : "No se pudo conectar con Odoo.");
    } finally {
      setConnectingDatabase(null);
    }
  }

  async function submitConnectAs(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!userDialogDatabase || !selectedUserId) return;
    setConnectingDatabase(userDialogDatabase);
    setUserDialogError("");
    try {
      await openOdooConnection(userDialogDatabase, selectedUserId);
      setUserDialogDatabase(null);
    } catch (caught) {
      setUserDialogError(caught instanceof Error ? caught.message : "No se pudo conectar con Odoo.");
    } finally {
      setConnectingDatabase(null);
    }
  }

  async function retrySsoBridge() {
    if (!selectedProject) return;
    setRetryingSso(true);
    try {
      const response = await fetch(`/api/projects/${selectedProject.id}/sso-bridge/retry`, { method: "POST" });
      if (!response.ok) throw new Error("No se pudo reintentar la activación del acceso seguro.");
      await loadProjects();
    } catch (caught) {
      setDatabaseError(caught instanceof Error ? caught.message : "No se pudo conectar con el servidor.");
    } finally {
      setRetryingSso(false);
    }
  }

  function updateRepository(index: number, field: keyof Repository, value: string) {
    setRepositories((items) => items.map((item, position) => position === index ? { ...item, [field]: value } : item));
  }

  function startNewProject() {
    resetForm();
    setDeployingId(null);
    setShowForm(true);
    setError("");
  }

  function cancelProjectForm() {
    resetForm();
    setDeployingId(null);
    setMasterPassword("");
    setError("");
  }

  const projectForm = showForm && (
    <form onSubmit={saveProject} className="mt-6 max-w-2xl space-y-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <h2 className="text-lg font-semibold text-white">{editingId ? "Editar proyecto" : "Nuevo proyecto"}</h2>
      <label className="block text-sm text-slate-300">Nombre<input className={inputClass} value={name} onChange={(event) => setName(event.target.value)} maxLength={100} required /></label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block text-sm text-slate-300">Versión de Odoo<input className={inputClass} value={odooVersion} onChange={(event) => setOdooVersion(event.target.value)} pattern="[0-9]{1,2}\.0" required /></label>
        <label className="block text-sm text-slate-300">Versión de PostgreSQL<input className={inputClass} value={postgresVersion} onChange={(event) => setPostgresVersion(event.target.value)} pattern="[0-9]{1,2}" required /></label>
      </div>
      <div><h3 className="text-sm font-semibold text-white">Repositorios de addons</h3><p className="mt-1 text-xs text-slate-400">URL HTTPS pública y rama.</p></div>
      {repositories.map((item, index) => (
        <div key={index} className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <label className="text-sm text-slate-300">URL {index + 1}<input className={inputClass} placeholder="https://github.com/OCA/web.git" value={item.repository} onChange={(event) => updateRepository(index, "repository", event.target.value)} maxLength={2048} required /></label>
          <label className="text-sm text-slate-300">Rama<input className={inputClass} placeholder="19.0" value={item.branch} onChange={(event) => updateRepository(index, "branch", event.target.value)} maxLength={100} required /></label>
          <button type="button" onClick={() => setRepositories((items) => items.filter((_, position) => position !== index))} className="rounded-lg border border-slate-700 px-3 py-2.5 text-sm text-slate-300">Quitar</button>
        </div>
      ))}
      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={repositories.length >= 30} onClick={() => setRepositories((items) => [...items, { repository: "", branch: odooVersion }])} className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200 disabled:opacity-50">Añadir repositorio</button>
        <button type="submit" disabled={saving} className="rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-50">{saving ? "Guardando…" : "Guardar"}</button>
        <button type="button" onClick={cancelProjectForm} className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200">Cancelar</button>
      </div>
    </form>
  );

  const deploymentForm = deployingId && (
    <form onSubmit={deployProject} className="mt-6 max-w-2xl space-y-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <h2 className="text-lg font-semibold text-white">Crear instancia</h2>
      <label className="block text-sm text-slate-300">Puerto local<input type="number" min={1024} max={65535} className={inputClass} value={port} onChange={(event) => setPort(event.target.value)} required /></label>
      <label className="block text-sm text-slate-300">Contraseña maestra de Odoo<input type="password" autoComplete="new-password" minLength={14} maxLength={256} className={inputClass} value={masterPassword} onChange={(event) => setMasterPassword(event.target.value)} required /></label>
      <label className="block text-sm text-slate-300">Configuración de Odoo<textarea className={`${inputClass} min-h-36 font-mono`} value={odooConfig} onChange={(event) => setOdooConfig(event.target.value)} maxLength={10000} required /></label>
      <div className="flex gap-3">
        <button disabled={saving} className="rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-50">{saving ? "Iniciando…" : "Crear instancia"}</button>
        <button type="button" onClick={cancelProjectForm} className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200">Cancelar</button>
      </div>
    </form>
  );

  return (
    <section>
      {mode === "detail" && loading ? (
        <p className="text-sm text-slate-400" role="status">Cargando proyecto…</p>
      ) : mode === "detail" && !selectedProject ? (
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <p className="text-sm text-slate-300">{error || "No se encontró este proyecto."}</p>
          {error && <button type="button" onClick={() => { setError(""); void loadProjects(); }} className="mt-3 text-sm text-cyan-300 underline">Reintentar</button>}
        </div>
      ) : selectedProject ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h1 className="text-2xl font-semibold text-white">{selectedProject.name}</h1>
            {selectedProject.deployment && <span className="rounded-full bg-slate-800 px-3 py-1 text-xs text-slate-300">{deploymentLabels[selectedProject.deployment.status]}</span>}
          </div>
          {error && <p role="alert" className="mt-4 text-sm text-rose-300">{error} <button type="button" onClick={() => { setError(""); void loadProjects(); }} className="underline">Reintentar</button></p>}
          {!selectedProject.deployment && !showForm && !deployingId && (
            <div className="mt-5 flex gap-3">
              <button type="button" onClick={() => editProject(selectedProject)} className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-200">Editar proyecto</button>
              <button type="button" onClick={() => { setDeployingId(selectedProject.id); setError(""); }} className="rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950">Crear instancia</button>
            </div>
          )}
          {selectedProject.deployment?.status === "ready" && (
            <p className="mt-3 text-sm text-slate-400" role="status">{selectedProject.deployment.stage} · Puerto {selectedProject.deployment.port}</p>
          )}
          {ssoPending && <p className="mt-4 text-sm text-slate-400" role="status">Activando el acceso seguro a Odoo…</p>}
          {selectedProject.deployment?.sso_bridge_status === "failed" && (
            <div className="mt-4 flex flex-wrap items-center gap-3" role="alert">
              <p className="text-sm text-rose-300">{selectedProject.deployment.sso_bridge_error || "El acceso seguro a Odoo no está disponible."}</p>
              <button type="button" onClick={() => void retrySsoBridge()} disabled={retryingSso} className="cursor-pointer rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200 disabled:opacity-50">{retryingSso ? "Reintentando…" : "Reintentar"}</button>
            </div>
          )}
          {selectedProject.deployment && ["queued", "running", "failed", "interrupted", "stopped"].includes(selectedProject.deployment.status) && (
            <p className="mt-4 text-sm text-slate-300" role="status">{selectedProject.deployment.stage}</p>
          )}
          {(showForm || deployingId) ? (
            <>{projectForm}{deploymentForm}</>
          ) : (
            <>
              {projectSection === "production" ? (
                <section className="mt-6">
                  {selectedProject.deployment?.status === "ready" ? (
                    <>
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <h2 className="text-lg font-semibold text-white">Bases de producción</h2>
                        <div className="flex gap-2">
                          <button type="button" onClick={() => void loadDatabases(selectedProject.id, undefined, true)} disabled={loadingDatabases} className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-300 disabled:opacity-50">{loadingDatabases ? "Actualizando…" : "Actualizar"}</button>
                          <button type="button" onClick={() => { setShowDatabaseForm((visible) => !visible); setDatabaseError(""); }} className="rounded-lg bg-cyan-400 px-3 py-2 text-sm font-semibold text-slate-950">{showDatabaseForm ? "Cancelar" : "Nueva base"}</button>
                        </div>
                      </div>
                      {databaseError && <p className="mt-4 text-sm text-rose-300" role="alert">{databaseError}</p>}
                      {databaseSuccess && <p className="mt-4 text-sm text-emerald-300" role="status">{databaseSuccess}</p>}
                      {showDatabaseForm && (
                        <form onSubmit={createDatabase} className="mt-5 max-w-xl space-y-4 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
                          <label className="block text-sm text-slate-300">Nombre de la base
                            <input className={inputClass} value={databaseName} onChange={(event) => setDatabaseName(event.target.value)} pattern="([a-z]|[a-z][a-z0-9_]{0,61}[a-z0-9])" maxLength={63} autoComplete="off" required />
                            <span className="mt-1 block text-xs text-slate-500">Minúsculas, números y guion bajo.</span>
                          </label>
                          <label className="block text-sm text-slate-300">Correo del administrador<input type="email" className={inputClass} value={databaseAdminEmail} onChange={(event) => setDatabaseAdminEmail(event.target.value)} maxLength={320} autoComplete="email" required /></label>
                          <label className="block text-sm text-slate-300">Contraseña del administrador<input type="password" className={inputClass} value={databaseAdminPassword} onChange={(event) => setDatabaseAdminPassword(event.target.value)} minLength={14} maxLength={256} autoComplete="new-password" required /></label>
                          <button type="submit" disabled={creatingDatabase} className="rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-50">{creatingDatabase ? "Creando base…" : "Crear base"}</button>
                        </form>
                      )}
                      {loadingDatabases ? (
                        <p className="mt-6 text-sm text-slate-400" role="status">Consultando bases de producción…</p>
                      ) : databaseError && databases.length === 0 ? (
                        <p className="mt-5 rounded-xl border border-slate-800 bg-slate-900/50 p-5 text-sm text-slate-400">No se pudo confirmar el inventario de bases. Usa “Actualizar” para volver a consultar.</p>
                      ) : databases.length === 0 ? (
                        <div className="mt-5 rounded-xl border border-dashed border-slate-700 px-5 py-10 text-center">
                          <p className="text-sm text-slate-300">No hay bases de producción en esta instancia.</p>
                          <p className="mt-1 text-xs text-slate-500">Puedes crear una base desde aquí.</p>
                        </div>
                      ) : (
                        <div className="mt-5 space-y-3">
                          {databases.map((database) => (
                            <article key={database} className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4 sm:flex-row sm:items-center">
                              <h3 className="min-w-0 flex-1 break-all font-semibold text-white">{database}</h3>
                              <div className="flex shrink-0 items-center gap-2">
                                <button type="button" onClick={() => void connectAsAdministrator(database)} disabled={!ssoReady || connectingDatabase !== null} className="cursor-pointer rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:opacity-50">{connectingDatabase === database ? "Abriendo…" : "Conectar"}</button>
                                <div className="relative">
                                  <button type="button" aria-label={`Más opciones para ${database}`} aria-haspopup="menu" aria-expanded={connectMenuDatabase === database} onClick={() => setConnectMenuDatabase((current) => current === database ? null : database)} disabled={!ssoReady} className="cursor-pointer rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200 hover:border-cyan-400 disabled:cursor-not-allowed disabled:opacity-50">
                                    <svg aria-hidden="true" className="size-4" viewBox="0 0 20 20" fill="currentColor"><path fillRule="evenodd" d="M5.22 7.47a.75.75 0 0 1 1.06 0L10 11.19l3.72-3.72a.75.75 0 1 1 1.06 1.06l-4.25 4.25a.75.75 0 0 1-1.06 0L5.22 8.53a.75.75 0 0 1 0-1.06Z" clipRule="evenodd" /></svg>
                                  </button>
                                  {connectMenuDatabase === database && (
                                    <div role="menu" className="absolute right-0 z-20 mt-2 w-48 rounded-lg border border-slate-700 bg-slate-950 p-1 shadow-xl">
                                      <button type="button" role="menuitem" onClick={() => void openConnectAs(database)} className="w-full cursor-pointer rounded-md px-3 py-2 text-left text-sm text-slate-200 hover:bg-slate-800">Conectar como…</button>
                                    </div>
                                  )}
                                </div>
                              </div>
                            </article>
                          ))}
                        </div>
                      )}
                    </>
                  ) : (
                    <>
                      <h2 className="text-lg font-semibold text-white">Bases de producción</h2>
                      <p className="mt-3 text-sm text-slate-400">La instancia debe estar disponible para consultar sus bases.</p>
                    </>
                  )}
                </section>
              ) : (
                <section className="mt-6">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div><h2 className="text-lg font-semibold text-white">Bases de prueba</h2><p className="mt-1 max-w-2xl text-sm text-slate-400">Serán copias de producción con datos neutralizados. La creación y neutralización aún no están implementadas.</p></div>
                    <button type="button" disabled title="Disponible próximamente" className="cursor-not-allowed rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-500">Crear base de prueba</button>
                  </div>
                  <div className="mt-5 rounded-xl border border-dashed border-slate-700 px-5 py-10 text-center">
                    <p className="text-sm text-slate-400">Todavía no hay bases de prueba.</p>
                    <p className="mt-1 text-xs text-slate-500">Esta sección es solo una vista previa.</p>
                  </div>
                </section>
              )}
            </>
          )}
        </>
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div><h1 className="text-2xl font-semibold text-white">Proyectos</h1><p className="mt-1 text-sm text-slate-400">Cada proyecto reúne una instancia Odoo y su PostgreSQL.</p></div>
            <button type="button" onClick={startNewProject} className="rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950">Nuevo proyecto</button>
          </div>
          {error && <p role="alert" className="mt-4 text-sm text-rose-300">{error} <button type="button" onClick={() => { setError(""); void loadProjects(); }} className="underline">Reintentar</button></p>}
          {projectForm}
          {loading ? <p className="mt-6 text-sm text-slate-400">Cargando proyectos…</p> : !error && projects.length === 0 ? (
            <div className="mt-6 rounded-xl border border-dashed border-slate-700 px-5 py-10 text-center"><p className="text-sm text-slate-300">Todavía no hay proyectos.</p><p className="mt-1 text-xs text-slate-500">Crea el primero para comenzar.</p></div>
          ) : (
            <div className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {projects.map((project) => (
                  <article key={project.id} role="link" tabIndex={0} aria-label={`Abrir proyecto ${project.name}`} onClick={() => router.push(`/projects/${project.id}`)} onKeyDown={(event) => { if (event.key === "Enter") router.push(`/projects/${project.id}`); }} className="cursor-pointer rounded-xl border border-slate-800 bg-slate-900/60 p-5 text-left transition hover:border-slate-600 hover:bg-slate-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400">
                  <span className="flex items-center justify-between gap-3"><span className="font-semibold text-white">{project.name}</span><span className="shrink-0 rounded-full bg-slate-800 px-2.5 py-1 text-xs text-slate-300">{project.deployment ? deploymentLabels[project.deployment.status] : "Borrador"}</span></span>
                  <span className="mt-2 block text-sm text-slate-400">Odoo {project.odoo_version}</span>
                  </article>
              ))}
            </div>
          )}
        </>
      )}
      {userDialogDatabase && selectedProject?.deployment && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <button type="button" aria-label="Cerrar selector de usuario" onClick={() => setUserDialogDatabase(null)} className="absolute inset-0 cursor-default" />
          <section role="dialog" aria-modal="true" aria-labelledby="connect-as-title" className="relative z-10 w-full max-w-lg rounded-xl border border-slate-700 bg-slate-950 p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 id="connect-as-title" className="text-lg font-semibold text-white">Conectar como</h2>
                <p className="mt-1 break-all text-sm text-slate-400">Base: {userDialogDatabase}</p>
              </div>
              <button type="button" onClick={() => setUserDialogDatabase(null)} className="cursor-pointer rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:border-slate-500">Cerrar</button>
            </div>
            {loadingUsers ? (
              <p className="mt-6 text-sm text-slate-400" role="status">Cargando usuarios internos activos…</p>
            ) : userDialogError ? (
              <p className="mt-6 text-sm text-rose-300" role="alert">{userDialogError}</p>
            ) : databaseUsers.length === 0 ? (
              <p className="mt-6 text-sm text-slate-400">No hay usuarios internos activos disponibles en esta base.</p>
            ) : (
              <form
                className="mt-5 space-y-4"
                onSubmit={submitConnectAs}
              >
                <label className="block text-sm text-slate-300">
                  Usuario
                  <select required value={selectedUserId} onChange={(event) => setSelectedUserId(event.target.value)} className={inputClass}>
                    <option value="">Selecciona un usuario</option>
                    {databaseUsers.map((user) => <option key={user.id} value={user.id}>{user.name} · {user.login}</option>)}
                  </select>
                </label>
                <button type="submit" disabled={!selectedUserId || !ssoReady || connectingDatabase !== null} className="cursor-pointer rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:opacity-50">{connectingDatabase === userDialogDatabase ? "Abriendo…" : "Conectar"}</button>
              </form>
            )}
          </section>
        </div>
      )}
    </section>
  );
}
