"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useTheme } from "@/components/ThemeProvider";
import { AccountSettingsModal } from "@/components/AccountSettingsModal";

type AuthUser = {
  user_id: string;
  username: string;
  role: "OFFICER" | "ADMIN";
};

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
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

  const handleLogout = () => {
    sessionStorage.removeItem("screening_access_token");
    sessionStorage.removeItem("screening_user");
    router.push("/");
    window.location.reload();
  };

  const navLinks = [
    { href: "/", label: "Check Photo" },
    { href: "/database", label: "Photo Database" },
  ];

  return (
    <>
      <header className="sticky top-0 z-50 w-full border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md transition-colors">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          {/* Brand Logo & Product Title */}
          <div className="flex items-center space-x-8">
            <Link href="/" className="flex items-center space-x-3 text-decoration-none group">
              <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-purple-600 via-indigo-600 to-purple-800 flex items-center justify-center text-white font-extrabold text-xl shadow-md group-hover:scale-105 transition-all">
                V
              </div>
              <div>
                <div className="flex items-center space-x-2">
                  <span className="font-extrabold text-slate-900 dark:text-white text-lg tracking-tight">Veridyn</span>
                  <span className="text-[10px] uppercase tracking-wider font-bold px-2 py-0.5 bg-purple-100 dark:bg-purple-950/80 text-purple-700 dark:text-purple-300 rounded-md border border-purple-200 dark:border-purple-800/60">
                    Enterprise
                  </span>
                </div>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 font-medium leading-none mt-0.5">Identity verification, made intelligent.</p>
              </div>
            </Link>

            {/* Main Navigation Links */}
            <nav className="hidden md:flex items-center space-x-1">
              {navLinks.map((link) => {
                const isActive = pathname === link.href;
                return (
                  <Link
                    key={link.href}
                    href={link.href}
                    className={`px-3.5 py-2 rounded-xl text-xs font-bold transition-all ${
                      isActive
                        ? "bg-purple-50 dark:bg-purple-950/60 text-purple-700 dark:text-purple-300 font-bold shadow-xs"
                        : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800/60"
                    }`}
                  >
                    {link.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          {/* Right Actions & Theme Switcher */}
          <div className="flex items-center space-x-3">
            {/* Engine Status Indicator */}
            <div className="hidden lg:flex items-center space-x-2 px-3 py-1 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/50 rounded-full text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
              </span>
              <span>Veridyn Engine v3.0</span>
            </div>

            {/* Theme Toggle Button */}
            <button
              onClick={toggleTheme}
              aria-label="Toggle Theme"
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700/80 transition-all group"
            >
              {theme === "light" ? (
                <span className="text-base group-hover:rotate-45 transition-transform inline-block">🌙</span>
              ) : (
                <span className="text-base group-hover:rotate-90 transition-transform inline-block">☀️</span>
              )}
            </button>

            {/* Account Settings Popup Button */}
            {authUser && (
              <button
                onClick={() => setIsSettingsOpen(true)}
                aria-label="Account Settings"
                className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700/80 transition-all group"
                title="Account Settings"
              >
                <span className="text-base group-hover:rotate-90 transition-transform inline-block">⚙️</span>
              </button>
            )}

            {/* User Session Info */}
            {authUser ? (
              <div className="flex items-center space-x-3 pl-2 border-l border-slate-200 dark:border-slate-800">
                <button
                  onClick={() => setIsSettingsOpen(true)}
                  className="flex items-center space-x-2 text-left hover:opacity-80 transition-opacity"
                >
                  <span
                    className={`text-[10px] font-bold px-2.5 py-1 rounded-full uppercase tracking-wider ${
                      authUser.role === "ADMIN"
                        ? "bg-purple-100 dark:bg-purple-950 text-purple-800 dark:text-purple-300 border border-purple-200 dark:border-purple-800"
                        : "bg-blue-100 dark:bg-blue-950 text-blue-800 dark:text-blue-300 border border-blue-200 dark:border-blue-800"
                    }`}
                  >
                    {authUser.role}
                  </span>
                  <div className="hidden sm:block text-right">
                    <div className="text-xs font-bold text-slate-800 dark:text-slate-200 leading-tight">{authUser.username}</div>
                    <div className="text-[10px] text-slate-400">Authenticated</div>
                  </div>
                </button>
                <button
                  onClick={handleLogout}
                  className="px-3 py-1.5 text-xs font-semibold text-slate-600 dark:text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg border border-slate-200 dark:border-slate-800 hover:border-rose-200 transition-colors"
                >
                  Sign Out
                </button>
              </div>
            ) : (
              <Link
                href="/database"
                className="px-3 py-1.5 text-xs font-bold text-purple-700 dark:text-purple-300 bg-purple-50 dark:bg-purple-950/60 hover:bg-purple-100 dark:hover:bg-purple-900/60 rounded-xl border border-purple-200 dark:border-purple-800/60 transition-colors"
              >
                + Add Photos
              </Link>
            )}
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
