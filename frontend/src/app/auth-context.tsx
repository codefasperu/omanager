"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

export type User = {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
};

type AuthStatus = "loading" | "signed_out" | "authenticated" | "unavailable";
type AuthContextValue = {
  status: AuthStatus;
  user: User | null;
  error: string;
  login: (email: string, password: string) => Promise<boolean>;
  logout: () => Promise<void>;
  clearError: () => void;
  retrySession: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/me", { cache: "no-store" })
      .then(async (response) => {
        if (response.status === 401) {
          if (active) setStatus("signed_out");
          return;
        }
        if (!response.ok) throw new Error("No se pudo consultar la sesión.");
        const currentUser = (await response.json()) as User;
        if (active) {
          setUser(currentUser);
          setStatus("authenticated");
          setError("");
        }
      })
      .catch(() => {
        if (active) {
          setError("No fue posible verificar la sesión con la API.");
          setStatus("unavailable");
        }
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  const login = useCallback(async (email: string, password: string) => {
    setError("");
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = (await response.json().catch(() => ({}))) as { detail?: string; user?: User };
      if (!response.ok || !body.user) {
        setError(response.status === 401 ? "Correo o contraseña incorrectos." : body.detail ?? "No se pudo iniciar sesión.");
        return false;
      }
      setUser(body.user);
      setStatus("authenticated");
      return true;
    } catch {
      setError("No se pudo conectar con el servidor. Inténtalo nuevamente.");
      return false;
    }
  }, []);

  const logout = useCallback(async () => {
    setError("");
    try {
      const response = await fetch("/api/auth/logout", { method: "POST" });
      if (!response.ok) {
        setError("No se pudo cerrar la sesión.");
        return;
      }
      setUser(null);
      setStatus("signed_out");
    } catch {
      setError("No se pudo conectar con el servidor.");
    }
  }, []);

  const value = useMemo<AuthContextValue>(() => ({
    status,
    user,
    error,
    login,
    logout,
    clearError: () => setError(""),
    retrySession: () => {
      setError("");
      setStatus("loading");
      setAttempt((current) => current + 1);
    },
  }), [status, user, error, login, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth debe usarse dentro de AuthProvider");
  return context;
}
