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
  signOut: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);
// Legacy key from builds that cached user/workspace PII in localStorage.
// It is only ever removed now; auth state lives in memory and is re-fetched
// from /api/auth/me on load.
const LEGACY_CACHE_KEY = "hirelens_auth_cache";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [role, setRole] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const setAuthState = useCallback((u: User | null, w: Workspace | null, r: string | null) => {
    setUser(u); setWorkspace(w); setRole(r);
  }, []);

  const refresh = useCallback(async () => {
    if (!getToken()) { setAuthState(null, null, null); setLoading(false); return; }
    try {
      const me = await api.me();
      setAuthState(me.user, me.workspace, me.role ?? null);
    } catch (e) {
      // Only drop the session on an explicit auth rejection, not a network blip.
      if (e && typeof e === "object" && "status" in e && (e as { status: number }).status === 401) {
        setToken(null); setAuthState(null, null, null);
      }
    } finally { setLoading(false); }
  }, [setAuthState]);

  useEffect(() => {
    try {
      window.localStorage.removeItem(LEGACY_CACHE_KEY);
      window.sessionStorage.removeItem(LEGACY_CACHE_KEY);
    } catch { /* storage unavailable */ }
    void refresh();
  }, [refresh]);

  const signIn = useCallback((data: AuthResponse) => {
    setToken(data.token);
    setAuthState(data.user, data.workspace, data.role ?? null);
    setLoading(false);
  }, [setAuthState]);

  const signOut = useCallback(async () => {
    // Revoke server-side first, while the token is still available, then
    // clear local state even if the request fails (offline, already expired).
    try {
      if (getToken()) await api.logout();
    } catch { /* local sign-out proceeds regardless */ }
    finally {
      setToken(null);
      setAuthState(null, null, null);
    }
  }, [setAuthState]);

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
