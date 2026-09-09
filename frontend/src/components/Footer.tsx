"use client";

import Link from "next/link";

export function Footer() {
  return (
    <footer className="w-full border-t border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md py-8 transition-colors">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-center justify-between gap-6">
        {/* Brand & Tagline */}
        <div className="flex items-center space-x-3">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-purple-600 to-indigo-700 flex items-center justify-center text-white font-extrabold text-lg shadow-sm">
            V
          </div>
          <div>
            <div className="font-extrabold text-slate-900 dark:text-white text-sm tracking-tight">VERIDYN</div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">Identity verification, made intelligent.</p>
          </div>
        </div>

        {/* Links */}
        <div className="flex flex-wrap items-center gap-6 text-xs font-semibold text-slate-600 dark:text-slate-400">
          <Link href="/" className="hover:text-purple-600 dark:hover:text-purple-400 transition-colors">Product</Link>
          <Link href="/verify" className="hover:text-purple-600 dark:hover:text-purple-400 transition-colors">Verification</Link>
          <Link href="/dataset" className="hover:text-purple-600 dark:hover:text-purple-400 transition-colors">Records</Link>
          <Link href="/analysis" className="hover:text-purple-600 dark:hover:text-purple-400 transition-colors">Reports</Link>
          <span className="text-slate-300 dark:text-slate-700">•</span>
          <span className="hover:text-slate-900 dark:hover:text-slate-200 cursor-pointer">Security</span>
          <span className="hover:text-slate-900 dark:hover:text-slate-200 cursor-pointer">Privacy</span>
          <span className="hover:text-slate-900 dark:hover:text-slate-200 cursor-pointer">Terms</span>
        </div>

        {/* Copyright */}
        <div className="text-xs text-slate-400 dark:text-slate-500 font-medium">
          © 2026 Veridyn. All rights reserved.
        </div>
      </div>
    </footer>
  );
}
