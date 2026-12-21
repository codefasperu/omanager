"use client";

import { FormEvent, useEffect, useState } from "react";

type User = {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
};

type ViewState = "loading" | "signed_out" | "authenticated" | "unavailable";

export default function HomePage() {
  const [view, setView] = useState<ViewState>("loading");
  const [user, setUser] = useState<User | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/me", { cache: "no-store" })
      .then(async (response) => {
        if (response.status === 401) {
          if (active) setView("signed_out");
          return;
        }
        if (!response.ok) throw new Error("No se pudo consultar la sesión.");
        const currentUser = (await response.json()) as User;
        if (active) {
          setUser(currentUser);
          setView("authenticated");
        }
      })
      .catch(() => {
        if (active) setView("unavailable");
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = (await response.json().catch(() => ({}))) as {
        detail?: string;
        user?: User;
      };
      if (!response.ok || !body.user) {
        setError(response.status === 401 ? "Correo o contraseña incorrectos." : body.detail ?? "No se pudo iniciar sesión.");
        return;
      }
      setUser(body.user);
      setPassword("");
      setView("authenticated");
    } catch {
      setError("No se pudo conectar con el servidor. Inténtalo nuevamente.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleLogout() {
    setError("");
    try {
      const response = await fetch("/api/auth/logout", { method: "POST" });
      if (!response.ok) {
        setError("No se pudo cerrar la sesión.");
        return;
      }
      setUser(null);
      setView("signed_out");
    } catch {
      setError("No se pudo conectar con el servidor.");
    }
  }

  if (view === "loading") {
    return (
      <main className="grid min-h-screen place-items-center text-sm text-slate-400" aria-live="polite">
        Verificando sesión…
      </main>
    );
  }

  if (view === "unavailable") {
    return (
      <main className="grid min-h-screen place-items-center px-6">
        <section className="max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-8 text-center shadow-2xl">
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-cyan-400">CODEFAS Manager</p>
          <h1 className="mt-4 text-2xl font-semibold text-white">Servicio temporalmente no disponible</h1>
          <p className="mt-3 text-sm leading-6 text-slate-400">
            No fue posible verificar la sesión con la API. Comprueba el estado de los servicios e inténtalo nuevamente.
          </p>
          <button
            className="mt-6 rounded-lg bg-cyan-400 px-4 py-2 font-semibold text-slate-950 hover:bg-cyan-300"
            onClick={() => window.location.reload()}
          >
            Reintentar
          </button>
        </section>
      </main>
    );
  }

  if (view === "authenticated" && user) {
    return (
      <main className="min-h-screen">
        <header className="flex items-center justify-between border-b border-slate-800 px-6 py-4 lg:px-10">
          <div>
            <p className="text-lg font-semibold text-white">CODEFAS Manager</p>
            <p className="text-xs text-slate-500">Administración de infraestructura</p>
          </div>
          <div className="flex items-center gap-4">
            <div className="hidden text-right sm:block">
              <p className="text-sm text-slate-200">{user.email}</p>
              <p className="text-xs capitalize text-slate-500">{user.role.replaceAll("_", " ")}</p>
            </div>
            <button
              onClick={handleLogout}
              className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-300 hover:border-slate-500 hover:text-white"
            >
              Cerrar sesión
            </button>
          </div>
        </header>
        <section className="mx-auto max-w-6xl px-6 py-12 lg:px-10">
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-cyan-400">Fase 1</p>
          <h1 className="mt-3 text-3xl font-semibold text-white">Infraestructura básica lista</h1>
          <p className="mt-3 max-w-2xl leading-7 text-slate-400">
            La sesión está autenticada. El inventario de contenedores y el estado de los servicios se mostrarán cuando
            comience el descubrimiento en la Fase 2.
          </p>
          <article className="mt-9 rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <p className="text-sm font-medium text-slate-200">Descubrimiento aún no iniciado</p>
            <p className="mt-2 text-sm leading-6 text-slate-400">
              No se muestran recursos de infraestructura hasta que el agente de solo lectura y las vistas de inventario
              estén implementados.
            </p>
          </article>
          {error && <p className="mt-6 text-sm text-rose-300" role="alert">{error}</p>}
        </section>
      </main>
    );
  }

  return (
    <main className="grid min-h-screen place-items-center px-5 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/90 p-8 shadow-2xl shadow-black/30">
        <div className="mb-8">
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-cyan-400">CODEFAS</p>
          <h1 className="mt-3 text-3xl font-semibold text-white">Manager</h1>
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
              onChange={(event) => setEmail(event.target.value)}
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
              onChange={(event) => setPassword(event.target.value)}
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
          Acceso restringido al equipo CODEFAS. La infraestructura solo se consulta; aún no se realizan cambios en servicios.
        </p>
      </section>
    </main>
  );
}
