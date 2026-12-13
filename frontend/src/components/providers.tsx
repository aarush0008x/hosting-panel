"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "@/lib/api";
import { BrandConfig, DEFAULT_BRAND_CONFIG } from "@/lib/brand";
import type { AuthMeResponse, PlatformConfigResponse } from "@/types/api";

type ThemeMode = "light" | "dark";

interface ThemeContextValue {
  theme: ThemeMode;
  toggleTheme: () => void;
  setTheme: (mode: ThemeMode) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme must be used inside Providers");
  return ctx;
}

interface AuthContextValue {
  session: AuthMeResponse | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  brand: BrandConfig;
  refreshAuth: () => Promise<void>;
  logout: () => Promise<void>;
  hasPermission: (code: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside Providers");
  return ctx;
}

interface ToastItem {
  id: string;
  tone: "success" | "error" | "info";
  message: string;
}

interface ToastContextValue {
  notify: (message: string, tone?: "success" | "error" | "info") => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside Providers");
  return ctx;
}

function InnerProviders({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [theme, setThemeState] = useState<ThemeMode>("light");
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? (window.localStorage.getItem("panel_theme") as ThemeMode | null) : null;
    const prefersDark =
      typeof window !== "undefined" && typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-color-scheme: dark)").matches
        : false;
    const preferred = saved ?? (prefersDark ? "dark" : "light");
    setThemeState(preferred);
    document.documentElement.classList.toggle("dark", preferred === "dark");
  }, []);

  const setTheme = useCallback((mode: ThemeMode) => {
    setThemeState(mode);
    if (typeof window !== "undefined") {
      window.localStorage.setItem("panel_theme", mode);
    }
    document.documentElement.classList.toggle("dark", mode === "dark");
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme(theme === "dark" ? "light" : "dark");
  }, [theme, setTheme]);

  const notify = useCallback((message: string, tone: "success" | "error" | "info" = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev, { id, tone, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 4500);
  }, []);

  const brandQuery = useQuery({
    queryKey: ["platform-config"],
    queryFn: () => apiRequest<PlatformConfigResponse>("/platform/config"),
    retry: 0,
    staleTime: 5 * 60 * 1000,
  });

  const authQuery = useQuery({
    queryKey: ["auth-me"],
    queryFn: () => apiRequest<AuthMeResponse>("/auth/me"),
    retry: false,
    staleTime: 30 * 1000,
  });

  const brand: BrandConfig = brandQuery.data
    ? {
        productName: brandQuery.data.product_name,
        tagline: brandQuery.data.tagline,
        version: brandQuery.data.version,
        supportEmail: brandQuery.data.support_email,
      }
    : DEFAULT_BRAND_CONFIG;

  const refreshAuth = useCallback(async () => {
    await queryClient.invalidateQueries({ queryKey: ["auth-me"] });
  }, [queryClient]);

  const logout = useCallback(async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } finally {
      queryClient.setQueryData(["auth-me"], null);
      await queryClient.invalidateQueries();
    }
  }, [queryClient]);

  const hasPermission = useCallback(
    (code: string) => {
      const perms = authQuery.data?.active_organization?.permissions ?? [];
      return perms.includes("platform:manage") || perms.includes(code);
    },
    [authQuery.data],
  );

  return (
    <ThemeContext.Provider value={{ theme, toggleTheme, setTheme }}>
      <ToastContext.Provider value={{ notify }}>
        <AuthContext.Provider
          value={{
            session: authQuery.data ?? null,
            isLoading: authQuery.isLoading,
            isAuthenticated: Boolean(authQuery.data?.user),
            brand,
            refreshAuth,
            logout,
            hasPermission,
          }}
        >
          {children}
          {toasts.length > 0 && (
            <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm" aria-live="polite">
              {toasts.map((toast) => (
                <div
                  key={toast.id}
                  className={`rounded-xl border px-4 py-3 text-sm shadow-lg ${
                    toast.tone === "error"
                      ? "border-red-500/30 bg-red-600 text-white"
                      : toast.tone === "success"
                        ? "border-emerald-500/30 bg-emerald-600 text-white"
                        : "border-[var(--border-subtle)] bg-[var(--surface-elevated)] text-[var(--text-primary)]"
                  }`}
                >
                  {toast.message}
                </div>
              ))}
            </div>
          )}
        </AuthContext.Provider>
      </ToastContext.Provider>
    </ThemeContext.Provider>
  );
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <InnerProviders>{children}</InnerProviders>
    </QueryClientProvider>
  );
}
