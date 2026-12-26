"use client";

import Link from "next/link";
import { useState } from "react";
import type { FormEvent } from "react";
import { useAuth } from "./auth-context";

export default function HomePage() {
  const { status, error, login, clearError } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    if (await login(email, password)) setPassword("");
    setSubmitting(false);
  }

  if (status === "authenticated") {
    return (
      <section>
        <h1 className="text-2xl font-semibold text-white">Resumen</h1>
        <p className="mt-2 text-sm text-slate-400">Tus proyectos Odoo, reunidos en un solo lugar.</p>
        <Link href="/projects" className="mt-5 inline-block rounded-lg bg-cyan-400 px-4 py-2.5 text-sm font-semibold text-slate-950">Ver proyectos</Link>
      </section>
    );
  }

  return (
    <main className="grid min-h-screen place-items-center px-5 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/90 p-8 shadow-2xl shadow-black/30">
        <div className="mb-8">
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-cyan-400">Administración de Odoo</p>
          <h1 className="mt-3 text-3xl font-semibold text-white">OManager</h1>
          <p className="mt-2 text-sm text-slate-400">Ingresa con tu cuenta de administración.</p>
        </div>
        <form onSubmit={handleLogin} className="space-y-5">
          <label className="block text-sm text-slate-300">
            Correo electrónico
            <input
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-3 text-white outline-none transition focus:border-cyan-400 focus:ring-2 focus:ring-cyan-400/20"
              type="email"
              name="email"
              autoComplete="username"
              required
              value={email}
              onChange={(event) => { setEmail(event.target.value); clearError(); }}
            />
          </label>
          <label className="block text-sm text-slate-300">
            Contraseña
            <input
              className="mt-2 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-3 text-white outline-none transition focus:border-cyan-400 focus:ring-2 focus:ring-cyan-400/20"
              type="password"
              name="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => { setPassword(event.target.value); clearError(); }}
            />
          </label>
          {error && <p className="text-sm text-rose-300" role="alert">{error}</p>}
          <button
            className="w-full rounded-lg bg-cyan-400 px-4 py-3 font-semibold text-slate-950 transition hover:bg-cyan-300 disabled:cursor-not-allowed disabled:opacity-60"
            type="submit"
            disabled={submitting}
          >
            {submitting ? "Ingresando…" : "Iniciar sesión"}
          </button>
        </form>
        <p className="mt-6 text-xs leading-5 text-slate-500">
          Acceso restringido al equipo de administración. Los despliegues nuevos se gestionan desde Proyectos.
        </p>
      </section>
    </main>
  );
}
