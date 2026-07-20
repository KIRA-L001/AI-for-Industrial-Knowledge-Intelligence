"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { TokenPair, User } from "./types";

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  setSession: (user: User, tokens: TokenPair) => void;
  setAccessToken: (token: string) => void;
  clear: () => void;
}

/** Dashboard variant, decided at signup (backend role is the source of truth). */
export type DashboardRole = "lead" | "engineer";

export function dashboardRole(user: User | null): DashboardRole {
  return user && (user.role === "engineer" || user.role === "viewer") ? "engineer" : "lead";
}

const ROLE_TITLES: Record<string, string> = {
  owner: "Lead Engineer",
  admin: "Plant Manager",
  engineer: "Engineer",
  viewer: "Viewer",
};

export function roleTitle(user: User | null): string {
  return ROLE_TITLES[user?.role ?? ""] ?? user?.role ?? "";
}

/** Persisted auth session (tokens + user) stored in localStorage. */
export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      setSession: (user, tokens) =>
        set({
          user,
          accessToken: tokens.access_token,
          refreshToken: tokens.refresh_token,
          isAuthenticated: true,
        }),
      setAccessToken: (token) => set({ accessToken: token }),
      clear: () =>
        set({
          user: null,
          accessToken: null,
          refreshToken: null,
          isAuthenticated: false,
        }),
    }),
    { name: "kira-auth" },
  ),
);
