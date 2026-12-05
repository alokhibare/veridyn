"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useTheme } from "@/components/ThemeProvider";
import { AccountSettingsModal } from "@/components/AccountSettingsModal";

type AuthUser = {
  user_id: string;
  username: string;
  role: "OFFICER" | "ADMIN";
};

export function Navbar() {
  const { theme, toggleTheme } = useTheme();
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);

  useEffect(() => {
    const storedUser = sessionStorage.getItem("screening_user");
    if (storedUser) {
      try {
        setAuthUser(JSON.parse(storedUser));
      } catch (e) {
        console.error("Failed to parse stored user", e);
      }
    }
  }, []);

  return (
    <>
      <header className="sticky top-0 z-50 w-full border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md transition-colors">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          {/* Brand Logo & Product Title */}
          <Link href="/" className="flex items-center space-x-3 text-decoration-none group">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-purple-600 via-indigo-600 to-purple-800 flex items-center justify-center text-white font-extrabold text-xl shadow-md group-hover:scale-105 transition-all">
              V
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <span className="font-extrabold text-slate-900 dark:text-white text-lg tracking-tight">Veridyn</span>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 font-medium leading-none mt-0.5">
                Identity verification, made intelligent.
              </p>
            </div>
          </Link>

          {/* Right Actions: Theme Switcher & Settings */}
          <div className="flex items-center space-x-3">
            <button
              onClick={toggleTheme}
              aria-label="Toggle Theme"
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700/80 transition-all group"
              title="Toggle Theme"
            >
              {theme === "light" ? (
                <span className="text-base group-hover:rotate-45 transition-transform inline-block">🌙</span>
              ) : (
                <span className="text-base group-hover:rotate-90 transition-transform inline-block">☀️</span>
              )}
            </button>

            <button
              onClick={() => setIsSettingsOpen(true)}
              aria-label="Settings"
              className="flex items-center space-x-1.5 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700/80 transition-all text-xs font-bold"
              title="Settings"
            >
              <span>⚙️</span>
              <span className="hidden sm:inline">Settings</span>
            </button>
          </div>
        </div>
      </header>

      <AccountSettingsModal
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        onUsernameUpdated={(newUsername) => {
          setAuthUser((prev) => (prev ? { ...prev, username: newUsername } : null));
        }}
      />
    </>
  );
}
