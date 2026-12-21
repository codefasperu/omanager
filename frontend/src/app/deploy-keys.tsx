"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

type DeployKey = { id: string; repository: string; public_key: string; created_at: string };

export default function DeployKeys() {
  const [keys, setKeys] = useState<DeployKey[]>([]);
  const [repository, setRepository] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const loadKeys = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/deploy-keys", { cache: "no-store" });
      if (!response.ok) {
        setError(response.status === 401 ? "La sesión ha caducado. Vuelve a iniciar sesión." : "No se pudieron cargar las claves o no tienes permiso.");
        return;
      }
      setKeys((await response.json()) as DeployKey[]);
    } catch {
      setError("No se pudo conectar con el servidor.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadKeys(); }, [loadKeys]);

  async function createKey(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const response = await fetch("/api/deploy-keys", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repository }),
      });
      if (!response.ok) {
        setError(response.status === 409 ? "Ya existe una clave para este repositorio." : response.status === 422 ? "Revisa el nombre del repositorio." : response.status === 401 ? "La sesión ha caducado. Vuelve a iniciar sesión." : "No se pudo generar la clave.");
        return;
      }
      setRepository("");
      await loadKeys();
    } catch {
      setError("No se pudo conectar con el servidor.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="mt-10 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <h2 className="text-lg font-semibold text-white">Claves para repositorios privados</h2>
      <p className="mt-2 text-sm leading-6 text-slate-400">Genera una clave por repositorio y registra la clave pública en GitHub: Settings → Deploy keys → Add deploy key. Deja desactivada la opción de escritura. OManager aún no verifica la autorización ni usa estas claves para clonar repositorios privados.</p>
      <form onSubmit={createKey} className="mt-5 flex flex-wrap items-end gap-3">
        <label className="min-w-60 flex-1 text-sm text-slate-300">Repositorio privado de GitHub
          <input className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white focus:border-cyan-400 focus:outline-none" placeholder="organización/repositorio" value={repository} onChange={(event) => setRepository(event.target.value)} pattern="[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+" maxLength={201} required />
        </label>
        <button type="submit" disabled={saving} className="rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950 disabled:opacity-50">{saving ? "Generando…" : "Generar clave"}</button>
      </form>
      {error && <p role="alert" className="mt-4 text-sm text-rose-300">{error} <button type="button" onClick={loadKeys} className="underline">Reintentar</button></p>}
      {loading ? <p className="mt-5 text-sm text-slate-400">Cargando claves…</p> : !error && keys.length === 0 ? <p className="mt-5 text-sm text-slate-400">Todavía no hay claves generadas.</p> : (
        <ul className="mt-5 space-y-4">{keys.map((key) => (
          <li key={key.id} className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
            <p className="text-sm font-semibold text-slate-200">{key.repository}</p>
            <p className="mt-2 text-xs text-slate-400">Clave pública para registrar en GitHub:</p>
            <code className="mt-2 block select-all break-all rounded bg-slate-900 p-3 text-xs leading-5 text-cyan-200">{key.public_key}</code>
          </li>
        ))}</ul>
      )}
    </section>
  );
}
