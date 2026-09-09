"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

export function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const pathname = usePathname();

  const links = [
    { href: "/", label: "Dashboard", icon: "📊" },
    { href: "/verify", label: "Verify Identity", icon: "📇" },
    { href: "/dataset", label: "Identity Records", icon: "🗃️" },
    { href: "/analysis", label: "Forensic Analysis", icon: "🔍" },
  ];

  return (
    <aside
      className={`fixed top-0 left-0 z-40 h-screen bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 transition-all duration-300 flex flex-col justify-between ${
        collapsed ? "w-16" : "w-64"
      }`}
    >
      {/* Top Brand Section */}
      <div>
        <div className="h-16 flex items-center justify-between px-4 border-b border-slate-200 dark:border-slate-800">
          <Link href="/" className="flex items-center space-x-3 text-decoration-none overflow-hidden">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-purple-600 via-indigo-600 to-purple-800 flex items-center justify-center text-white font-black text-xl shadow-md shrink-0">
              V
            </div>
            {!collapsed && (
              <div className="animate-fade-in">
                <span className="font-extrabold text-slate-900 dark:text-white text-lg tracking-tight">VERIDYN</span>
                <span className="block text-[10px] text-purple-600 dark:text-purple-400 font-bold uppercase tracking-wider leading-none mt-0.5">
                  Identity Suite
                </span>
              </div>
            )}
          </Link>
          <button
            onClick={onToggle}
            aria-label="Toggle Sidebar"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            {collapsed ? "→" : "←"}
          </button>
        </div>

        {/* Navigation Items */}
        <nav className="p-3 space-y-1.5">
          {links.map((link) => {
            const isActive = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`flex items-center space-x-3 px-3 py-2.5 rounded-xl text-xs font-bold transition-all ${
                  isActive
                    ? "bg-purple-600 text-white shadow-md"
                    : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/80 hover:text-slate-900 dark:hover:text-white"
                }`}
                title={collapsed ? link.label : undefined}
              >
                <span className="text-base shrink-0">{link.icon}</span>
                {!collapsed && <span className="truncate">{link.label}</span>}
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Bottom Footer Note */}
      {!collapsed && (
        <div className="p-4 border-t border-slate-200 dark:border-slate-800 text-[11px] text-slate-400 dark:text-slate-500 animate-fade-in">
          <div className="font-bold text-slate-700 dark:text-slate-300">Veridyn Platform</div>
          <div>Identity verification, made intelligent.</div>
        </div>
      )}
    </aside>
  );
}
