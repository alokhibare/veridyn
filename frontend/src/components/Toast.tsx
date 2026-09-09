"use client";

import { createContext, useContext, useState } from "react";

type ToastMessage = {
  id: string;
  type: "success" | "warning" | "error" | "info";
  message: string;
};

type ToastContextType = {
  showToast: (message: string, type?: "success" | "warning" | "error" | "info") => void;
};

const ToastContext = createContext<ToastContextType | undefined>(undefined);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const showToast = (message: string, type: "success" | "warning" | "error" | "info" = "info") => {
    const id = Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  };

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div className="fixed bottom-5 right-5 z-50 space-y-2 max-w-sm w-full">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`p-4 rounded-2xl shadow-xl border text-xs font-bold flex items-center justify-between animate-scale-in ${
              t.type === "success"
                ? "bg-emerald-500 text-white border-emerald-600"
                : t.type === "warning"
                ? "bg-amber-500 text-white border-amber-600"
                : t.type === "error"
                ? "bg-rose-600 text-white border-rose-700"
                : "bg-purple-600 text-white border-purple-700"
            }`}
          >
            <span>{t.message}</span>
            <button
              onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
              className="ml-3 font-bold opacity-80 hover:opacity-100"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx;
}
