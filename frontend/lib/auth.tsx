"use client";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, getToken, setToken } from "./api";
import type { AuthResponse, User, Workspace } from "./types";

type AuthState = {
  user: User | null;
  workspace: Workspace | null;
  role: string | null;
  loading: boolean;
  signIn: (data: AuthResponse) => void;
  signOut: () => void;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);
const CACHE_KEY = "hirelens_auth_cache";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [role, setRole] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const persist = useCallback((u: User | null, w: Workspace | null, r: string | null) => {
    setUser(u); setWorkspace(w); setRole(r);
    try {
      if (u) window.localStorage.setItem(CACHE_KEY, JSON.stringify({ user: u, workspace: w, role: r }));
      else window.localStorage.removeItem(CACHE_KEY);
    } catch { /* storage unavailable */ }
  }, []);

  const refresh = useCallback(async () => {
    if (!getToken()) { persist(null, null, null); setLoading(false); return; }
    try {
      const me = await api.me();
      persist(me.user, me.workspace, me.role ?? null);
    } catch (e) {
      // Only drop the session on an explicit auth rejection, not a network blip.
      if (e && typeof e === "object" && "status" in e && (e as { status: number }).status === 401) {
        setToken(null); persist(null, null, null);
      }
    } finally { setLoading(false); }
  }, [persist]);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(CACHE_KEY);
      if (raw && getToken()) {
        const cached = JSON.parse(raw);
        setUser(cached.user ?? null); setWorkspace(cached.workspace ?? null); setRole(cached.role ?? null);
      }
    } catch { /* ignore */ }
    void refresh();
  }, [refresh]);

  const signIn = useCallback((data: AuthResponse) => {
    setToken(data.token);
    persist(data.user, data.workspace, data.role ?? null);
    setLoading(false);
  }, [persist]);

  const signOut = useCallback(() => { setToken(null); persist(null, null, null); }, [persist]);

  return (
    <AuthContext.Provider value={{ user, workspace, role, loading, signIn, signOut, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
