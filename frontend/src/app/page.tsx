"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { AnalysisResultsView } from "./analysis/page";

type ScreeningResult = {
  case_id: string;
  screening_id: string;
  document_type: string;
  document_hash: string;
  audit_timestamp: string;
  audit_modules: string[];
  risk: { level: "low" | "medium" | "high"; score: number; reasons: string[] };
  ocr: { mode: string; message: string; confidence: number | null; fields: { name: string; value: string | null; status: string }[] };
  validation: { name: string; status: string; message: string }[];
  tampering: { assessment: string; message: string; risk_score: number; indicators: string[] };
  metadata: { status: string; format: string; width: number | null; height: number | null; findings: string[] };
  face_verification: { result: string; reason: string };
  face_comparison: { status: string; document_face: { status: string }; presented_face: { status: string }; comparison: { available: boolean; similarity_signal?: number | null; method: string }; review: { message: string } };
  audit_record_hash: string;
  integration_status: string;
};

type CaseSummary = { case_id: string; document_type: string; risk_level: string | null; risk_score: number | null; screening_status: string; created_at: string; completed_at: string | null; mode: string };
type DemoScenario = { id: string; name: string; description: string; document_type: string; document_label: string };

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";
type AuthUser = { user_id: string; username: string; role: "OFFICER" | "ADMIN" };

export default function Home() {
  const [token, setToken] = useState<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [loginName, setLoginName] = useState("alokhibare99@gmail.com");
  const [loginPassword, setLoginPassword] = useState("alok@2007");
  const [showPassword, setShowPassword] = useState(false);
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");

  const [documentType, setDocumentType] = useState("passport");
  const [file, setFile] = useState<File | null>(null);
  const [presentedPerson, setPresentedPerson] = useState<File | null>(null);
  const [result, setResult] = useState<ScreeningResult | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<CaseSummary[]>([]);
  const [demoScenarios, setDemoScenarios] = useState<DemoScenario[]>([]);
  const [demoLoading, setDemoLoading] = useState("");
  const [dragActive, setDragActive] = useState(false);

  useEffect(() => {
    const storedToken = sessionStorage.getItem("screening_access_token");
    const storedUser = sessionStorage.getItem("screening_user");
    if (storedToken && storedUser) {
      setToken(storedToken);
      try {
        setAuthUser(JSON.parse(storedUser));
      } catch (e) {
        console.error(e);
      }
    }
    setAuthReady(true);
  }, []);

  useEffect(() => {
    if (authReady && token) {
      void loadDemoScenarios();
      void loadHistory();
    }
  }, [authReady, token]);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoginLoading(true);
    setLoginError("");
    try {
      const response = await fetch(`${apiBase}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: loginName, password: loginPassword })
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Invalid operator credentials.");
      sessionStorage.setItem("screening_access_token", payload.access_token);
      sessionStorage.setItem("screening_user", JSON.stringify(payload.user));
      setToken(payload.access_token);
      setAuthUser(payload.user);
      setLoginPassword("");
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoginLoading(false);
    }
  }

  async function authenticatedRequest(input: RequestInfo | URL, init: RequestInit = {}) {
    let currentToken = token || sessionStorage.getItem("screening_access_token");
    const headers = new Headers(init.headers);
    if (currentToken) headers.set("Authorization", `Bearer ${currentToken}`);
    
    let response = await fetch(input, { ...init, headers });

    if (response.status === 401) {
      sessionStorage.removeItem("screening_access_token");
      sessionStorage.removeItem("screening_user");
      setToken(null);
      setAuthUser(null);

      try {
        const loginRes = await fetch(`${apiBase}/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: loginName || "alokhibare99@gmail.com", password: loginPassword || "alok@2007" })
        });
        if (loginRes.ok) {
          const payload = await loginRes.json();
          sessionStorage.setItem("screening_access_token", payload.access_token);
          sessionStorage.setItem("screening_user", JSON.stringify(payload.user));
          setToken(payload.access_token);
          setAuthUser(payload.user);

          const retryHeaders = new Headers(init.headers);
          retryHeaders.set("Authorization", `Bearer ${payload.access_token}`);
          response = await fetch(input, { ...init, headers: retryHeaders });
        }
      } catch (e) {
        console.error("Auto-authentication recovery failed", e);
      }
    }

    return response;
  }

  async function runDemo(scenario: DemoScenario) {
    setDemoLoading(scenario.id);
    setError("");
    try {
      const response = await authenticatedRequest(`${apiBase}/demo/scenarios/${scenario.id}/run`, { method: "POST" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Scenario execution failed.");
      setResult(payload);
      void loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo execution failed.");
    } finally {
      setDemoLoading("");
    }
  }

  async function loadDemoScenarios() {
    try {
      const response = await authenticatedRequest(`${apiBase}/demo/scenarios`);
      if (response.ok) setDemoScenarios(await response.json());
    } catch (e) {
      console.error(e);
    }
  }

  async function loadHistory() {
    try {
      const response = await authenticatedRequest(`${apiBase}/cases?page=1&page_size=10`);
      const payload = await response.json();
      if (response.ok) setHistory(payload.items || []);
    } catch (e) {
      console.error(e);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      setError("Please select a physical or digital document image to screen.");
      return;
    }
    setLoading(true);
    setError("");
    setResult(null);

    const form = new FormData();
    form.append("document_type", documentType);
    form.append("document", file);
    if (presentedPerson) form.append("presented_person", presentedPerson);

    try {
      const response = await authenticatedRequest(`${apiBase}/screening/analyze`, { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Screening analysis failed.");
      setResult(payload);
      void loadHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Screening analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  async function exportReport(caseId: string) {
    try {
      const response = await authenticatedRequest(`${apiBase}/cases/${encodeURIComponent(caseId)}/report`);
      if (!response.ok) return;
      const blob = await response.blob();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `${caseId}-forensic-audit.pdf`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (e) {
      console.error(e);
    }
  }

  if (!authReady) return null;

  // Unauthenticated Login Panel
  if (!token || !authUser) {
    return (
      <main className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex items-center justify-center p-4 transition-colors">
        <div className="max-w-md w-full bg-white dark:bg-slate-900 rounded-3xl shadow-2xl border border-slate-200 dark:border-slate-800 p-8 space-y-6 animate-scale-in">
          <div className="flex items-center space-x-3.5">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-purple-600 via-indigo-600 to-purple-800 flex items-center justify-center text-white font-extrabold text-2xl shadow-lg">
              V
            </div>
            <div>
              <h1 className="text-xl font-extrabold text-slate-900 dark:text-white tracking-tight">Veridyn Identity</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">Identity verification, made intelligent.</p>
            </div>
          </div>

          <form onSubmit={login} className="space-y-4 pt-2">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                Operator Email / ID
              </label>
              <input
                type="text"
                value={loginName}
                onChange={(e) => setLoginName(e.target.value)}
                required
                className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition-all font-medium"
                placeholder="alokhibare99@gmail.com"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                Security Passkey
              </label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  required
                  className="w-full px-4 py-2.5 pr-11 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-600 transition-all font-medium"
                  placeholder="••••••••"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors p-1"
                >
                  {showPassword ? (
                    <span className="text-base select-none" title="Hide password">👁️</span>
                  ) : (
                    <span className="text-base select-none" title="Show password">🙈</span>
                  )}
                </button>
              </div>
            </div>

            {loginError && (
              <div className="p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-400 rounded-xl text-xs font-semibold animate-fade-in">
                {loginError}
              </div>
            )}

            <button
              type="submit"
              disabled={loginLoading}
              className="w-full py-3 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 text-white font-bold rounded-xl text-sm shadow-md hover:shadow-lg transition-all btn-spring btn-shimmer"
            >
              {loginLoading ? "Authenticating Session..." : "Authorize Operator Access →"}
            </button>

            <div className="pt-2 text-center text-xs text-slate-400 dark:text-slate-500 font-mono">
              System Preset: <code className="bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 px-1.5 py-0.5 rounded font-mono">alokhibare99@gmail.com / alok@2007</code>
            </div>
          </form>
        </div>
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-slide-up">
        {/* Header Hero */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs relative overflow-hidden">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 relative z-10">
            <div>
              <div className="inline-flex items-center space-x-2 px-3.5 py-1 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800/80 rounded-full text-xs font-bold text-purple-700 dark:text-purple-300 mb-3 animate-pulse-glow">
                <span className="w-2 h-2 rounded-full bg-purple-600 animate-pulse"></span>
                <span>Multi-Signal Forensic Document Screening Engine</span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
                Authenticity & Tampering Analysis
              </h1>
              <p className="text-sm text-slate-600 dark:text-slate-400 mt-1 max-w-2xl leading-relaxed">
                Extract mandatory document fields via OCR, evaluate micro-typography and baseline drift, verify facial biometric features, inspect error-level compression (ELA), and calculate structural similarity.
              </p>
            </div>

            {/* Quick KPI Stat Cards */}
            <div className="grid grid-cols-2 gap-3 min-w-[260px]">
              <div className="p-4 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80 rounded-2xl text-center interactive-card">
                <div className="text-3xl font-black text-purple-600 dark:text-purple-400">{history.length}</div>
                <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mt-1">Screened Cases</div>
              </div>
              <div className="p-4 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80 rounded-2xl text-center interactive-card">
                <div className="text-3xl font-black text-emerald-600 dark:text-emerald-400">
                  {history.filter((h) => h.risk_level === "low").length}
                </div>
                <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mt-1">Passed Low Risk</div>
              </div>
            </div>
          </div>
        </div>



        {/* Upload Intake Form & Results Display */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Intake Sidebar Form */}
          <div className="lg:col-span-1 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs h-fit space-y-6">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Document Intake</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Upload identity document for verification.</p>
            </div>

            <form onSubmit={submit} className="space-y-5">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                  Document Classification
                </label>
                <select
                  value={documentType}
                  onChange={(e) => setDocumentType(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white font-semibold focus:ring-2 focus:ring-purple-600 transition-all"
                >
                  <option value="passport">Passport (ICAO 9303)</option>
                  <option value="national_id">National ID / Resident Card</option>
                  <option value="driver_license">Driver License</option>
                </select>
              </div>

              {/* Drag and Drop Container */}
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                  Document Image <span className="text-rose-500">*</span>
                </label>
                <div
                  onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragActive(false);
                    if (e.dataTransfer.files?.[0]) setFile(e.dataTransfer.files[0]);
                  }}
                  className={`p-5 border-2 border-dashed rounded-2xl text-center transition-all cursor-pointer ${
                    dragActive
                      ? "border-purple-500 bg-purple-50 dark:bg-purple-950/40 scale-[1.02]"
                      : "border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 hover:border-purple-400"
                  }`}
                >
                  <input
                    type="file"
                    id="doc-upload"
                    accept="image/*,.pdf"
                    onChange={(e) => setFile(e.target.files?.[0] || null)}
                    className="hidden"
                  />
                  <label htmlFor="doc-upload" className="cursor-pointer space-y-1 block">
                    <div className="text-3xl animate-bounce">📄</div>
                    <div className="text-xs font-bold text-slate-800 dark:text-slate-200">
                      {file ? file.name : "Drop document file here or click to browse"}
                    </div>
                    <div className="text-[10px] text-slate-400">Supports PNG, JPG, JPEG, PDF up to 15MB</div>
                  </label>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                  Live Presented Facial Photo <span className="text-slate-400 font-normal">(Optional)</span>
                </label>
                <input
                  type="file"
                  accept="image/*"
                  onChange={(e) => setPresentedPerson(e.target.files?.[0] || null)}
                  className="w-full text-xs text-slate-600 dark:text-slate-400 file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-slate-100 dark:file:bg-slate-800 file:text-slate-700 dark:file:text-slate-300 hover:file:bg-slate-200 transition-all cursor-pointer"
                />
              </div>

              {error && (
                <div className="p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-400 rounded-xl text-xs font-semibold animate-scale-in">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full py-3.5 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 text-white font-bold rounded-xl text-xs uppercase tracking-wider transition-all shadow-md flex items-center justify-center gap-2 btn-spring btn-shimmer"
              >
                {loading ? (
                  <>
                    <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                    <span>Analyzing Document...</span>
                  </>
                ) : (
                  <span>Run Multi-Signal Screening →</span>
                )}
              </button>
            </form>

            {/* Case Log List */}
            <div className="pt-4 border-t border-slate-200 dark:border-slate-800 space-y-3">
              <h3 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">Recent Case Log</h3>
              {history.length === 0 ? (
                <div className="text-xs text-slate-400 italic">No recent cases recorded.</div>
              ) : (
                <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                  {history.map((c) => (
                    <div key={c.case_id} className="p-2.5 bg-slate-50 dark:bg-slate-800/60 rounded-xl border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs interactive-card">
                      <div>
                        <div className="font-mono font-bold text-slate-900 dark:text-slate-100">{c.case_id}</div>
                        <div className="text-[10px] text-slate-400 uppercase">{c.document_type}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                            c.risk_level === "low"
                              ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300"
                              : c.risk_level === "medium"
                              ? "bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300"
                              : "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300"
                          }`}
                        >
                          {c.risk_level || "pending"}
                        </span>
                        <button
                          onClick={() => exportReport(c.case_id)}
                          className="text-[10px] font-bold text-purple-600 dark:text-purple-400 hover:underline"
                        >
                          PDF
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Results View Display Container */}
          <div className="lg:col-span-2">
            {result ? (
              <div className="animate-scale-in">
                <AnalysisResultsView result={result} onReset={() => setResult(null)} />
              </div>
            ) : (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-12 text-center shadow-xs flex flex-col items-center justify-center min-h-[440px]">
                <div className="w-16 h-16 rounded-2xl bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-400 flex items-center justify-center text-3xl font-bold mb-4 shadow-inner animate-pulse-glow">
                  🔍
                </div>
                <h3 className="text-lg font-extrabold text-slate-900 dark:text-white">Veridyn Engine Ready</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mt-1 mb-6 leading-relaxed">
                  Select a scenario preset above or upload a document file to execute multi-signal evidence extraction.
                </p>
                <div className="flex flex-wrap justify-center gap-3 text-xs font-semibold text-slate-500 dark:text-slate-400">
                  <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-emerald-500"></span> OCR Extraction</span>
                  <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-purple-500"></span> Micro-Typography</span>
                  <span className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-blue-500"></span> Biometric Face Match</span>
                </div>
              </div>
            )}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}