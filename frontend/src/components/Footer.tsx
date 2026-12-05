"use client";

export function Footer() {
  return (
    <footer className="w-full border-t border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md py-6 transition-colors">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center space-x-3">
          <div className="w-7 h-7 rounded-xl bg-gradient-to-br from-purple-600 to-indigo-700 flex items-center justify-center text-white font-extrabold text-sm shadow-sm">
            V
          </div>
          <div>
            <div className="font-extrabold text-slate-900 dark:text-white text-sm tracking-tight">VERIDYN</div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">Identity verification, made intelligent.</p>
          </div>
        </div>

        <div className="text-xs text-slate-400 dark:text-slate-500 font-medium">
          © 2026 Veridyn. All rights reserved.
        </div>
      </div>
    </footer>
  );
}
