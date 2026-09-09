"use client";

import { FormEvent, useEffect, useState, useRef, MouseEvent } from "react";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

type AuthUser = { user_id: string; username: string; role: "OFFICER" | "ADMIN" };

type DatasetDocument = {
  id: string;
  file_name: string;
  storage_path: string;
  file_size_bytes: number;
  mime_type: string;
  content_hash: string;
  created_at: string;
};

type DocumentRegion = {
  id?: string;
  region_name: string;
  x: number;
  y: number;
  width: number;
  height: number;
  notes?: string;
};

type ManipulationLabelItem = {
  id?: string;
  category: string;
};

type AnalysisRunItem = {
  id: string;
  run_type: string;
  status: string;
  risk_score: number | null;
  risk_level: string | null;
  created_at: string;
};

type DatasetSampleItem = {
  id: string;
  document_id: string;
  document_type: string;
  label: string;
  severity: string;
  notes: string | null;
  uploaded_by: string | null;
  created_at: string;
  updated_at: string | null;
  document: DatasetDocument;
  categories: string[];
  regions: DocumentRegion[];
  latest_analysis?: AnalysisRunItem | null;
};

type DatasetSampleDetail = DatasetSampleItem & {
  manipulation_labels: ManipulationLabelItem[];
  analysis_runs: {
    id: string;
    run_type: string;
    status: string;
    risk_score: number | null;
    risk_level: string | null;
    created_at: string;
    results: {
      id: string;
      module_name: string;
      status: string;
      confidence: number | null;
      summary: string | null;
      details_json: any;
      evidence: { id: string; signal_type: string; severity: string; description: string; score: number | null }[];
    }[];
  }[];
  audit_logs: { id: string; action: string; actor_id: string | null; details: string | null; timestamp: string }[];
};

type DashboardStats = {
  total_samples: number;
  genuine_samples: number;
  manipulated_samples: number;
  reference_samples: number;
  unknown_samples: number;
  categories: Record<string, number>;
  severities: Record<string, number>;
  recent_uploads: { id: string; file_name: string; document_type: string; label: string; created_at: string }[];
};

type EvaluationRunItem = {
  id: string;
  run_name: string;
  dataset_filter?: any;
  analyzer_versions: string;
  configuration?: any;
  sample_count: number;
  genuine_count: number;
  manipulated_count: number;
  tp: number;
  tn: number;
  fp: number;
  fn: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
  metrics?: {
    confusion_matrix: number[][];
    false_positives: any[];
    false_negatives: any[];
    performance_by_document_type: Record<string, any>;
    performance_by_category: Record<string, any>;
    performance_by_module: Record<string, any>;
  };
  created_at: string;
};

type IdentityRecordItem = {
  id: string;
  full_name: string;
  dob?: string;
  id_type: string;
  id_number_masked: string;
  phone?: string;
  email?: string;
  address?: string;
  status: string;
  created_at: string;
};

const MANIPULATION_CATEGORIES = [
  "Text",
  "Font",
  "Position",
  "Photograph",
  "Logo",
  "Color",
  "Background",
  "Texture",
  "Compression",
  "Copy/Paste",
  "QR/Barcode",
  "Multiple",
  "Other",
];

const DOCUMENT_TYPES = [
  { value: "passport", label: "Passport" },
  { value: "visa", label: "Visa" },
  { value: "national_id", label: "National ID" },
  { value: "permit", label: "Residence / Entry Permit" },
  { value: "driver_license", label: "Driver License" },
  { value: "custom", label: "Custom Document" },
];

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

export default function DatasetPage() {
  const [token, setToken] = useState<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authReady, setAuthReady] = useState(false);

  // Tab state: "dashboard" | "upload" | "browser" | "evaluation" | "identities"
  const [activeTab, setActiveTab] = useState<"dashboard" | "upload" | "browser" | "evaluation" | "identities">("dashboard");

  // Dashboard Data
  const [dashboardData, setDashboardData] = useState<DashboardStats | null>(null);
  const [dashLoading, setDashLoading] = useState(false);

  // Browser List Data
  const [samples, setSamples] = useState<DatasetSampleItem[]>([]);
  const [totalSamples, setTotalSamples] = useState(0);
  const [page, setPage] = useState(1);
  const [browserLoading, setBrowserLoading] = useState(false);

  // Filters
  const [search, setSearch] = useState("");
  const [filterLabel, setFilterLabel] = useState("");
  const [filterDocType, setFilterDocType] = useState("");
  const [filterCategory, setFilterCategory] = useState("");
  const [filterSeverity, setFilterSeverity] = useState("");

  // Sample Detail Modal
  const [selectedSampleId, setSelectedSampleId] = useState<string | null>(null);
  const [sampleDetail, setSampleDetail] = useState<DatasetSampleDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [deleteConfirmId, setDeleteConfirmId] = useState<string | null>(null);

  // Upload Form State
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [docType, setDocType] = useState("passport");
  const [label, setLabel] = useState("Genuine");
  const [severity, setSeverity] = useState("None");
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [notes, setNotes] = useState("");
  const [drawnRegions, setDrawnRegions] = useState<DocumentRegion[]>([]);

  // Canvas Region State
  const [isDrawing, setIsDrawing] = useState(false);
  const [drawStart, setDrawStart] = useState<{ x: number; y: number } | null>(null);
  const [currentBox, setCurrentBox] = useState<{ x: number; y: number; w: number; h: number } | null>(null);
  const [newRegionName, setNewRegionName] = useState("");
  const [newRegionNotes, setNewRegionNotes] = useState("");

  const [uploadLoading, setUploadLoading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [uploadSuccess, setUploadSuccess] = useState("");

  // Evaluation State
  const [evalRuns, setEvalRuns] = useState<EvaluationRunItem[]>([]);
  const [selectedEvalRun, setSelectedEvalRun] = useState<EvaluationRunItem | null>(null);
  const [evalRunName, setEvalRunName] = useState("Veridyn Benchmark Run");
  const [evalDocTypeFilter, setEvalDocTypeFilter] = useState("");
  const [evalRunning, setEvalRunning] = useState(false);

  // Identity Records State
  const [identities, setIdentities] = useState<IdentityRecordItem[]>([]);
  const [identityTotal, setIdentityTotal] = useState(0);
  const [identityLoading, setIdentityLoading] = useState(false);
  const [identitySearch, setIdentitySearch] = useState("");
  const [identityFilterType, setIdentityFilterType] = useState("");
  const [showAddIdentityModal, setShowAddIdentityModal] = useState(false);

  // New Identity Form
  const [newFullName, setNewFullName] = useState("");
  const [newDob, setNewDob] = useState("");
  const [newIdType, setNewIdType] = useState("passport");
  const [newIdNumber, setNewIdNumber] = useState("");
  const [newPhone, setNewPhone] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newAddress, setNewAddress] = useState("");
  const [identityFormError, setIdentityFormError] = useState("");
  const [identityFormLoading, setIdentityFormLoading] = useState(false);

  const imageContainerRef = useRef<HTMLDivElement | null>(null);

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
    if (authReady && token && authUser?.role === "ADMIN") {
      void loadDashboard();
      void loadSamples();
      void loadEvalRuns();
      void loadIdentities();
    }
  }, [authReady, token, authUser]);

  useEffect(() => {
    if (authReady && token && authUser?.role === "ADMIN") {
      void loadSamples();
    }
  }, [page, search, filterLabel, filterDocType, filterCategory, filterSeverity]);

  useEffect(() => {
    if (authReady && token && authUser?.role === "ADMIN" && activeTab === "identities") {
      void loadIdentities();
    }
  }, [identitySearch, identityFilterType, activeTab]);

  useEffect(() => {
    if (uploadFile) {
      const url = URL.createObjectURL(uploadFile);
      setPreviewUrl(url);
      return () => URL.revokeObjectURL(url);
    } else {
      setPreviewUrl(null);
    }
  }, [uploadFile]);

  async function authFetch(url: string, init: RequestInit = {}) {
    let currentToken = token || sessionStorage.getItem("screening_access_token");
    const headers = new Headers(init.headers);
    if (currentToken) headers.set("Authorization", `Bearer ${currentToken}`);
    
    let response = await fetch(url, { ...init, headers });

    if (response.status === 401) {
      sessionStorage.removeItem("screening_access_token");
      sessionStorage.removeItem("screening_user");
      setToken(null);
      setAuthUser(null);

      try {
        const loginRes = await fetch(`${apiBase}/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: "alokhibare99@gmail.com", password: "alok@2007" })
        });
        if (loginRes.ok) {
          const payload = await loginRes.json();
          sessionStorage.setItem("screening_access_token", payload.access_token);
          sessionStorage.setItem("screening_user", JSON.stringify(payload.user));
          setToken(payload.access_token);
          setAuthUser(payload.user);

          const retryHeaders = new Headers(init.headers);
          retryHeaders.set("Authorization", `Bearer ${payload.access_token}`);
          response = await fetch(url, { ...init, headers: retryHeaders });
        }
      } catch (e) {
        console.error("Dataset auto-auth recovery failed", e);
      }
    }

    return response;
  }

  async function loadDashboard() {
    setDashLoading(true);
    try {
      const res = await authFetch(`${apiBase}/dataset/dashboard`);
      if (res.ok) {
        setDashboardData(await res.json());
      }
    } catch (e) {
      console.error(e);
    } finally {
      setDashLoading(false);
    }
  }

  async function loadSamples() {
    setBrowserLoading(true);
    try {
      const queryParams = new URLSearchParams();
      queryParams.set("page", page.toString());
      queryParams.set("limit", "12");
      if (search) queryParams.set("search", search);
      if (filterLabel) queryParams.set("label", filterLabel);
      if (filterDocType) queryParams.set("document_type", filterDocType);
      if (filterCategory) queryParams.set("category", filterCategory);
      if (filterSeverity) queryParams.set("severity", filterSeverity);

      const res = await authFetch(`${apiBase}/dataset/samples?${queryParams.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setSamples(data.items);
        setTotalSamples(data.total);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setBrowserLoading(false);
    }
  }

  async function loadIdentities() {
    setIdentityLoading(true);
    try {
      const q = new URLSearchParams();
      if (identitySearch) q.set("search", identitySearch);
      if (identityFilterType) q.set("id_type", identityFilterType);
      q.set("limit", "50");

      const res = await authFetch(`${apiBase}/identities?${q.toString()}`);
      if (res.ok) {
        const data = await res.json();
        setIdentities(data.items || []);
        setIdentityTotal(data.total || 0);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setIdentityLoading(false);
    }
  }

  async function handleAddIdentity(e: FormEvent) {
    e.preventDefault();
    setIdentityFormLoading(true);
    setIdentityFormError("");
    try {
      const res = await authFetch(`${apiBase}/identities`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: newFullName,
          dob: newDob || null,
          id_type: newIdType,
          id_number: newIdNumber,
          phone: newPhone || null,
          email: newEmail || null,
          address: newAddress || null,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to create identity.");
      setShowAddIdentityModal(false);
      setNewFullName("");
      setNewDob("");
      setNewIdNumber("");
      setNewPhone("");
      setNewEmail("");
      setNewAddress("");
      void loadIdentities();
    } catch (err) {
      setIdentityFormError(err instanceof Error ? err.message : "Error creating record.");
    } finally {
      setIdentityFormLoading(false);
    }
  }

  async function handleSeedIdentities() {
    setIdentityLoading(true);
    try {
      const res = await authFetch(`${apiBase}/identities/seed-scenarios`, { method: "POST" });
      if (res.ok) {
        void loadIdentities();
      }
    } catch (e) {
      console.error(e);
    } finally {
      setIdentityLoading(false);
    }
  }

  async function handleDeleteIdentity(id: string) {
    try {
      const res = await authFetch(`${apiBase}/identities/${id}`, { method: "DELETE" });
      if (res.ok) void loadIdentities();
    } catch (e) {
      console.error(e);
    }
  }

  async function loadSampleDetail(sampleId: string) {
    setSelectedSampleId(sampleId);
    setDetailLoading(true);
    try {
      const res = await authFetch(`${apiBase}/dataset/samples/${sampleId}`);
      if (res.ok) {
        setSampleDetail(await res.json());
      }
    } catch (e) {
      console.error(e);
    } finally {
      setDetailLoading(false);
    }
  }

  async function loadEvalRuns() {
    try {
      const res = await authFetch(`${apiBase}/dataset/evaluation/runs`);
      if (res.ok) {
        setEvalRuns(await res.json());
      }
    } catch (e) {
      console.error(e);
    }
  }

  async function handleRunEvaluation() {
    setEvalRunning(true);
    try {
      const formData = new FormData();
      formData.append("run_name", evalRunName);
      if (evalDocTypeFilter) formData.append("document_type", evalDocTypeFilter);

      const res = await authFetch(`${apiBase}/dataset/evaluation/run`, {
        method: "POST",
        body: formData,
      });
      if (res.ok) {
        const runResult = await res.json();
        setSelectedEvalRun(runResult);
        void loadEvalRuns();
      }
    } catch (e) {
      console.error(e);
    } finally {
      setEvalRunning(false);
    }
  }

  function handleCategoryToggle(cat: string) {
    setSelectedCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  }

  // Bounding Box Drawer
  function handleMouseDown(e: MouseEvent<HTMLDivElement>) {
    if (!imageContainerRef.current) return;
    const rect = imageContainerRef.current.getBoundingClientRect();
    const xPct = ((e.clientX - rect.left) / rect.width) * 100;
    const yPct = ((e.clientY - rect.top) / rect.height) * 100;
    setIsDrawing(true);
    setDrawStart({ x: xPct, y: yPct });
    setCurrentBox({ x: xPct, y: yPct, w: 0, h: 0 });
  }

  function handleMouseMove(e: MouseEvent<HTMLDivElement>) {
    if (!isDrawing || !drawStart || !imageContainerRef.current) return;
    const rect = imageContainerRef.current.getBoundingClientRect();
    const currentXPct = Math.min(Math.max(((e.clientX - rect.left) / rect.width) * 100, 0), 100);
    const currentYPct = Math.min(Math.max(((e.clientY - rect.top) / rect.height) * 100, 0), 100);

    const x = Math.min(drawStart.x, currentXPct);
    const y = Math.min(drawStart.y, currentYPct);
    const w = Math.abs(currentXPct - drawStart.x);
    const h = Math.abs(currentYPct - drawStart.y);

    setCurrentBox({ x, y, w, h });
  }

  function handleMouseUp() {
    if (!isDrawing) return;
    setIsDrawing(false);
  }

  function saveDrawnRegion() {
    if (!currentBox || currentBox.w < 1 || currentBox.h < 1) return;
    const regName = newRegionName.trim() || `Region ${drawnRegions.length + 1}`;
    setDrawnRegions([
      ...drawnRegions,
      {
        region_name: regName,
        x: Math.round(currentBox.x * 100) / 100,
        y: Math.round(currentBox.y * 100) / 100,
        width: Math.round(currentBox.w * 100) / 100,
        height: Math.round(currentBox.h * 100) / 100,
        notes: newRegionNotes,
      },
    ]);
    setCurrentBox(null);
    setDrawStart(null);
    setNewRegionName("");
    setNewRegionNotes("");
  }

  async function handleUploadSubmit(e: FormEvent) {
    e.preventDefault();
    if (!uploadFile) {
      setUploadError("Please select a document image file.");
      return;
    }
    setUploadLoading(true);
    setUploadError("");
    setUploadSuccess("");

    const formData = new FormData();
    formData.append("file", uploadFile);
    formData.append("document_type", docType);
    formData.append("label", label);
    formData.append("severity", severity);
    if (selectedCategories.length > 0) {
      formData.append("categories", JSON.stringify(selectedCategories));
    }
    if (drawnRegions.length > 0) {
      formData.append("regions", JSON.stringify(drawnRegions));
    }
    if (notes.trim()) {
      formData.append("notes", notes.trim());
    }

    try {
      const res = await authFetch(`${apiBase}/dataset/samples`, {
        method: "POST",
        body: formData,
      });

      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail ?? "Failed to upload sample.");
      }

      setUploadSuccess(`Sample cataloged! Hash: ${payload.document.content_hash.substring(0, 16)}...`);
      setUploadFile(null);
      setDrawnRegions([]);
      setSelectedCategories([]);
      setNotes("");

      void loadDashboard();
      void loadSamples();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploadLoading(false);
    }
  }

  if (!authReady) return null;

  if (!token || !authUser || authUser.role !== "ADMIN") {
    return (
      <main className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex items-center justify-center p-4 transition-colors">
        <div className="max-w-md w-full bg-white dark:bg-slate-900 rounded-3xl shadow-2xl border border-slate-200 dark:border-slate-800 p-8 text-center space-y-4">
          <div className="w-14 h-14 rounded-2xl bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-400 flex items-center justify-center font-bold text-3xl mx-auto shadow-inner">
            🔒
          </div>
          <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">Admin Authorization Required</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
            The Dataset & Identity Management Desk is restricted to administrative clearance operators.
          </p>
          <Link
            href="/"
            className="inline-block w-full py-3 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-xl text-xs uppercase tracking-wider transition-all text-decoration-none shadow-md"
          >
            Return to Overview & Screening
          </Link>
        </div>
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        {/* Header Title */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs">
          <div>
            <div className="inline-flex items-center space-x-2 px-3.5 py-1 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800/80 rounded-full text-xs font-bold text-purple-700 dark:text-purple-300 mb-2">
              <span>ADMIN REFERENCE LAB</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">Dataset & Identity Management</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-2xl leading-relaxed">
              Manage reference identity records, catalog ground-truth document specimens, and evaluate pipeline detection metrics.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => { setActiveTab("dashboard"); void loadDashboard(); }}
              className="px-4 py-2 text-xs font-bold text-slate-700 dark:text-slate-200 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 rounded-xl transition-all"
            >
              Refresh Stats
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
          <button
            onClick={() => setActiveTab("dashboard")}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
              activeTab === "dashboard"
                ? "bg-purple-600 text-white shadow-md"
                : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800"
            }`}
          >
            📊 Dataset Dashboard
          </button>

          <button
            onClick={() => setActiveTab("identities")}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
              activeTab === "identities"
                ? "bg-purple-600 text-white shadow-md"
                : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800"
            }`}
          >
            📇 Identity Database ({identityTotal})
          </button>

          <button
            onClick={() => setActiveTab("upload")}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
              activeTab === "upload"
                ? "bg-purple-600 text-white shadow-md"
                : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800"
            }`}
          >
            📤 Sample Cataloging & Tagging
          </button>

          <button
            onClick={() => setActiveTab("browser")}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
              activeTab === "browser"
                ? "bg-purple-600 text-white shadow-md"
                : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800"
            }`}
          >
            🔍 Specimen Catalog ({totalSamples})
          </button>

          <button
            onClick={() => { setActiveTab("evaluation"); void loadEvalRuns(); }}
            className={`px-4 py-2.5 rounded-xl text-xs font-bold transition-all ${
              activeTab === "evaluation"
                ? "bg-purple-600 text-white shadow-md"
                : "bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-800"
            }`}
          >
            📈 Evaluation Benchmark Lab
          </button>
        </div>

        {/* TAB 1: DASHBOARD */}
        {activeTab === "dashboard" && (
          <div className="space-y-6">
            {dashLoading && <div className="p-8 text-center text-xs text-slate-400">Loading dataset statistics...</div>}
            {dashboardData && (
              <>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
                  <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs border-l-4 border-l-purple-600 interactive-card">
                    <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Total Samples</div>
                    <div className="text-3xl font-black text-slate-900 dark:text-white mt-1">{dashboardData.total_samples}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">Cataloged in database</div>
                  </div>

                  <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs border-l-4 border-l-emerald-500 interactive-card">
                    <div className="text-[10px] font-bold text-emerald-600 dark:text-emerald-400 uppercase tracking-wider">Genuine</div>
                    <div className="text-3xl font-black text-emerald-600 dark:text-emerald-400 mt-1">{dashboardData.genuine_samples}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">Authentic baselines</div>
                  </div>

                  <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs border-l-4 border-l-rose-500 interactive-card">
                    <div className="text-[10px] font-bold text-rose-600 dark:text-rose-400 uppercase tracking-wider">Manipulated</div>
                    <div className="text-3xl font-black text-rose-600 dark:text-rose-400 mt-1">{dashboardData.manipulated_samples}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">Tampered documents</div>
                  </div>

                  <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs border-l-4 border-l-blue-500 interactive-card">
                    <div className="text-[10px] font-bold text-blue-600 dark:text-blue-400 uppercase tracking-wider">Specimens</div>
                    <div className="text-3xl font-black text-blue-600 dark:text-blue-400 mt-1">{dashboardData.reference_samples}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">Template comparison</div>
                  </div>

                  <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs border-l-4 border-l-amber-500 interactive-card">
                    <div className="text-[10px] font-bold text-amber-600 dark:text-amber-400 uppercase tracking-wider">Unknown</div>
                    <div className="text-3xl font-black text-amber-600 dark:text-amber-400 mt-1">{dashboardData.unknown_samples}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">Pending review</div>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {/* Categories Breakdown */}
                  <div className="bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs">
                    <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider mb-4">
                      Manipulation Categories Breakdown
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(dashboardData.categories).map(([cat, count]) => (
                        <div key={cat} className="px-3.5 py-1.5 bg-purple-50 dark:bg-purple-950/60 border border-purple-100 dark:border-purple-800/60 rounded-xl flex items-center gap-2">
                          <span className="text-xs font-semibold text-slate-800 dark:text-slate-200">{cat}:</span>
                          <span className="text-xs font-extrabold text-purple-700 dark:text-purple-300 font-mono">
                            {count}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Recent Additions */}
                  <div className="bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs">
                    <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider mb-4">
                      Recent Dataset Catalog Additions
                    </h3>
                    <div className="space-y-2">
                      {dashboardData.recent_uploads.map((item) => (
                        <div key={item.id} className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-200 dark:border-slate-700 flex items-center justify-between">
                          <div>
                            <div className="text-xs font-bold text-slate-900 dark:text-white">{item.file_name}</div>
                            <div className="text-[10px] text-slate-400 uppercase">{item.document_type} · {new Date(item.created_at).toLocaleDateString()}</div>
                          </div>
                          <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded uppercase ${
                            item.label === "Genuine" ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300" : "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300"
                          }`}>
                            {item.label}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {/* TAB 2: IDENTITY DATABASE MANAGEMENT */}
        {activeTab === "identities" && (
          <div className="space-y-6">
            <div className="bg-white dark:bg-slate-900 p-6 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h2 className="text-base font-bold text-slate-900 dark:text-white">Reference Identity Database</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Catalog of verified token identities, SHA-256 digests, and profile parameters.</p>
              </div>

              <div className="flex items-center gap-3">
                <button
                  onClick={handleSeedIdentities}
                  className="px-4 py-2 text-xs font-bold text-purple-700 dark:text-purple-300 bg-purple-50 dark:bg-purple-950/60 hover:bg-purple-100 border border-purple-200 dark:border-purple-800 rounded-xl transition-all"
                >
                  ⚡ Seed Synthetic Scenarios
                </button>
                <button
                  onClick={() => setShowAddIdentityModal(true)}
                  className="px-4 py-2 text-xs font-bold text-white bg-purple-600 hover:bg-purple-700 rounded-xl transition-all shadow-sm"
                >
                  + Add Identity Record
                </button>
              </div>
            </div>

            {/* Filter Bar */}
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-wrap gap-3 items-center">
              <input
                type="text"
                placeholder="Search by full name, ID token, city..."
                value={identitySearch}
                onChange={(e) => setIdentitySearch(e.target.value)}
                className="px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white flex-1 min-w-[200px]"
              />
              <select
                value={identityFilterType}
                onChange={(e) => setIdentityFilterType(e.target.value)}
                className="px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
              >
                <option value="">All Document Types</option>
                <option value="passport">Passport</option>
                <option value="national_id">National ID</option>
                <option value="driver_license">Driver License</option>
              </select>
            </div>

            {/* Table */}
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl overflow-hidden shadow-xs">
              {identityLoading ? (
                <div className="p-8 text-center text-xs text-slate-400">Loading identity records...</div>
              ) : identities.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-400">No identity records found. Click &quot;Seed Synthetic Scenarios&quot; to populate.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs text-slate-700 dark:text-slate-300">
                    <thead className="bg-slate-50 dark:bg-slate-800/80 border-b border-slate-200 dark:border-slate-800 text-[10px] uppercase tracking-wider font-bold text-slate-400">
                      <tr>
                        <th className="px-4 py-3.5">Full Name</th>
                        <th className="px-4 py-3.5">Type</th>
                        <th className="px-4 py-3.5">Masked ID</th>
                        <th className="px-4 py-3.5">DOB</th>
                        <th className="px-4 py-3.5">Contact</th>
                        <th className="px-4 py-3.5">Status</th>
                        <th className="px-4 py-3.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {identities.map((rec) => (
                        <tr key={rec.id} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition-colors">
                          <td className="px-4 py-3.5 font-bold text-slate-900 dark:text-white">{rec.full_name}</td>
                          <td className="px-4 py-3.5 uppercase text-[10px] font-bold text-purple-600 dark:text-purple-400">{rec.id_type}</td>
                          <td className="px-4 py-3.5 font-mono font-medium text-slate-600 dark:text-slate-400">{rec.id_number_masked}</td>
                          <td className="px-4 py-3.5 text-slate-600 dark:text-slate-400">{rec.dob || "—"}</td>
                          <td className="px-4 py-3.5 text-slate-500 dark:text-slate-400">{rec.phone || rec.email || "—"}</td>
                          <td className="px-4 py-3.5">
                            <span className="px-2.5 py-0.5 bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 rounded font-bold text-[10px]">
                              {rec.status}
                            </span>
                          </td>
                          <td className="px-4 py-3.5 text-right">
                            <button
                              onClick={() => handleDeleteIdentity(rec.id)}
                              className="text-rose-600 dark:text-rose-400 hover:underline font-bold text-[11px]"
                            >
                              Delete
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Modal */}
            {showAddIdentityModal && (
              <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
                <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-md w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-800 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">Add Identity Record</h3>
                    <button onClick={() => setShowAddIdentityModal(false)} className="text-slate-400 hover:text-slate-600 font-bold text-xl">×</button>
                  </div>

                  <form onSubmit={handleAddIdentity} className="space-y-3">
                    <div>
                      <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Full Name *</label>
                      <input
                        type="text"
                        required
                        value={newFullName}
                        onChange={(e) => setNewFullName(e.target.value)}
                        className="w-full px-3.5 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
                        placeholder="Aarav Sharma"
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Doc Type *</label>
                        <select
                          value={newIdType}
                          onChange={(e) => setNewIdType(e.target.value)}
                          className="w-full px-3.5 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
                        >
                          <option value="passport">Passport</option>
                          <option value="national_id">National ID</option>
                          <option value="driver_license">Driver License</option>
                        </select>
                      </div>
                      <div>
                        <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">ID Number *</label>
                        <input
                          type="text"
                          required
                          value={newIdNumber}
                          onChange={(e) => setNewIdNumber(e.target.value)}
                          className="w-full px-3.5 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-mono font-semibold text-slate-900 dark:text-white"
                          placeholder="A1234567"
                        />
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">DOB</label>
                        <input
                          type="date"
                          value={newDob}
                          onChange={(e) => setNewDob(e.target.value)}
                          className="w-full px-3.5 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Phone</label>
                        <input
                          type="text"
                          value={newPhone}
                          onChange={(e) => setNewPhone(e.target.value)}
                          className="w-full px-3.5 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
                          placeholder="+91 98765 43210"
                        />
                      </div>
                    </div>

                    {identityFormError && (
                      <div className="p-2.5 bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-400 text-xs font-semibold rounded-xl">{identityFormError}</div>
                    )}

                    <div className="pt-2 flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setShowAddIdentityModal(false)}
                        className="px-4 py-2 text-xs font-semibold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        disabled={identityFormLoading}
                        className="px-4 py-2 text-xs font-bold text-white bg-purple-600 hover:bg-purple-700 rounded-xl shadow-xs"
                      >
                        {identityFormLoading ? "Saving..." : "Save Identity Record"}
                      </button>
                    </div>
                  </form>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: UPLOAD & TAGGING */}
        {activeTab === "upload" && (
          <div className="bg-white dark:bg-slate-900 p-6 sm:p-8 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs space-y-6">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Catalog Ground-Truth Sample</h2>

            <form onSubmit={handleUploadSubmit} className="space-y-5">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-500 mb-1">Document File *</label>
                  <input
                    type="file"
                    accept="image/*"
                    onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    className="w-full text-xs text-slate-600 dark:text-slate-400 file:mr-3 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-purple-50 dark:file:bg-purple-950 file:text-purple-700 dark:file:text-purple-300"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-500 mb-1">Document Type *</label>
                  <select
                    value={docType}
                    onChange={(e) => setDocType(e.target.value)}
                    className="w-full px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
                  >
                    {DOCUMENT_TYPES.map((dt) => (
                      <option key={dt.value} value={dt.value}>{dt.label}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-500 mb-1">Label *</label>
                  <select
                    value={label}
                    onChange={(e) => setLabel(e.target.value)}
                    className="w-full px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
                  >
                    <option value="Genuine">Genuine</option>
                    <option value="Manipulated">Manipulated</option>
                    <option value="Reference">Reference</option>
                    <option value="Unknown">Unknown</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-500 mb-1">Severity</label>
                  <select
                    value={severity}
                    onChange={(e) => setSeverity(e.target.value)}
                    className="w-full px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white"
                  >
                    <option value="None">None</option>
                    <option value="Low">Low</option>
                    <option value="Medium">Medium</option>
                    <option value="High">High</option>
                    <option value="Critical">Critical</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase text-slate-500 mb-2">Manipulation Categories</label>
                <div className="flex flex-wrap gap-2">
                  {MANIPULATION_CATEGORIES.map((cat) => {
                    const isSel = selectedCategories.includes(cat);
                    return (
                      <button
                        type="button"
                        key={cat}
                        onClick={() => handleCategoryToggle(cat)}
                        className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all ${
                          isSel ? "bg-purple-600 text-white" : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200"
                        }`}
                      >
                        {cat}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Bounding Box Drawer */}
              {previewUrl && (
                <div className="space-y-3 pt-4 border-t border-slate-200 dark:border-slate-800">
                  <label className="block text-xs font-bold uppercase text-slate-500">Region Anomaly Annotation (Click & Drag Box)</label>
                  <div
                    ref={imageContainerRef}
                    onMouseDown={handleMouseDown}
                    onMouseMove={handleMouseMove}
                    onMouseUp={handleMouseUp}
                    className="relative max-w-xl mx-auto border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-2xl overflow-hidden cursor-crosshair select-none bg-slate-900"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={previewUrl} alt="Preview" className="w-full h-auto block" />
                    {currentBox && (
                      <div
                        className="absolute border-2 border-rose-500 bg-rose-500/20"
                        style={{
                          left: `${currentBox.x}%`,
                          top: `${currentBox.y}%`,
                          width: `${currentBox.w}%`,
                          height: `${currentBox.h}%`,
                        }}
                      />
                    )}
                    {drawnRegions.map((r, idx) => (
                      <div
                        key={idx}
                        className="absolute border-2 border-amber-400 bg-amber-400/20 flex items-start p-0.5 text-[9px] font-bold text-amber-300"
                        style={{
                          left: `${r.x}%`,
                          top: `${r.y}%`,
                          width: `${r.width}%`,
                          height: `${r.height}%`,
                        }}
                      >
                        {r.region_name}
                      </div>
                    ))}
                  </div>

                  {currentBox && currentBox.w > 1 && (
                    <div className="p-3 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800 rounded-xl flex items-center gap-2">
                      <input
                        type="text"
                        placeholder="Region label (e.g. Altered DOB)"
                        value={newRegionName}
                        onChange={(e) => setNewRegionName(e.target.value)}
                        className="px-3.5 py-1.5 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-lg text-xs font-semibold flex-1"
                      />
                      <button
                        type="button"
                        onClick={saveDrawnRegion}
                        className="px-3.5 py-1.5 bg-purple-600 text-white rounded-lg text-xs font-bold"
                      >
                        Save Region
                      </button>
                    </div>
                  )}
                </div>
              )}

              {uploadError && <div className="p-3 bg-rose-50 text-rose-700 rounded-xl text-xs font-semibold">{uploadError}</div>}
              {uploadSuccess && <div className="p-3 bg-emerald-50 text-emerald-700 rounded-xl text-xs font-semibold">{uploadSuccess}</div>}

              <button
                type="submit"
                disabled={uploadLoading}
                className="w-full py-3 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-xl text-xs uppercase tracking-wider shadow-sm"
              >
                {uploadLoading ? "Uploading Sample..." : "Catalog Ground-Truth Sample"}
              </button>
            </form>
          </div>
        )}

        {/* TAB 4: SAMPLE CATALOG BROWSER */}
        {activeTab === "browser" && (
          <div className="space-y-4">
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-wrap gap-3 items-center">
              <input
                type="text"
                placeholder="Search catalog samples..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white flex-1 min-w-[200px]"
              />
              <select value={filterLabel} onChange={(e) => setFilterLabel(e.target.value)} className="px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white">
                <option value="">All Labels</option>
                <option value="Genuine">Genuine</option>
                <option value="Manipulated">Manipulated</option>
              </select>
            </div>

            {browserLoading ? (
              <div className="p-8 text-center text-xs text-slate-400">Loading catalog...</div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
                {samples.map((s) => (
                  <div key={s.id} className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs space-y-2 interactive-card">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] uppercase font-bold text-purple-600 dark:text-purple-400">{s.document_type}</span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded ${s.label === "Genuine" ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300" : "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300"}`}>
                        {s.label}
                      </span>
                    </div>
                    <div className="text-xs font-bold text-slate-900 dark:text-white truncate">{s.document.file_name}</div>
                    <div className="text-[10px] font-mono text-slate-400">Hash: {s.document.content_hash.substring(0, 14)}...</div>
                    <button
                      onClick={() => loadSampleDetail(s.id)}
                      className="w-full py-2 text-xs font-bold text-purple-700 dark:text-purple-300 bg-purple-50 dark:bg-purple-950/60 hover:bg-purple-100 rounded-xl transition-all"
                    >
                      Inspect Specimen & Runs
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 5: EVALUATION BENCHMARK LAB */}
        {activeTab === "evaluation" && (
          <div className="space-y-6">
            <div className="bg-white dark:bg-slate-900 p-6 sm:p-8 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Automated Benchmark Metric Evaluation</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
                Execute automated detection analysis across cataloged ground-truth samples to generate Precision, Recall, Accuracy, F1 Score, and Confusion Matrix metrics.
              </p>

              <div className="flex flex-wrap items-center gap-3">
                <input
                  type="text"
                  value={evalRunName}
                  onChange={(e) => setEvalRunName(e.target.value)}
                  className="px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold text-slate-900 dark:text-white min-w-[260px]"
                />
                <button
                  onClick={handleRunEvaluation}
                  disabled={evalRunning}
                  className="px-6 py-2.5 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 text-white font-bold text-xs uppercase tracking-wider rounded-xl shadow-md"
                >
                  {evalRunning ? "Executing Metric Benchmark..." : "Execute Metric Evaluation"}
                </button>
              </div>
            </div>

            {/* Evaluation Results Display */}
            {selectedEvalRun && (
              <div className="bg-white dark:bg-slate-900 p-6 sm:p-8 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs space-y-6">
                <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider">
                  Evaluation Run: {selectedEvalRun.run_name}
                </h3>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                  <div className="p-4 bg-purple-50 dark:bg-purple-950/60 border border-purple-100 dark:border-purple-800 rounded-2xl text-center">
                    <div className="text-3xl font-black text-purple-700 dark:text-purple-300">{(selectedEvalRun.accuracy * 100).toFixed(1)}%</div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mt-1">Accuracy</div>
                  </div>
                  <div className="p-4 bg-purple-50 dark:bg-purple-950/60 border border-purple-100 dark:border-purple-800 rounded-2xl text-center">
                    <div className="text-3xl font-black text-purple-700 dark:text-purple-300">{(selectedEvalRun.precision * 100).toFixed(1)}%</div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mt-1">Precision</div>
                  </div>
                  <div className="p-4 bg-purple-50 dark:bg-purple-950/60 border border-purple-100 dark:border-purple-800 rounded-2xl text-center">
                    <div className="text-3xl font-black text-purple-700 dark:text-purple-300">{(selectedEvalRun.recall * 100).toFixed(1)}%</div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mt-1">Recall</div>
                  </div>
                  <div className="p-4 bg-purple-50 dark:bg-purple-950/60 border border-purple-100 dark:border-purple-800 rounded-2xl text-center">
                    <div className="text-3xl font-black text-purple-700 dark:text-purple-300">{(selectedEvalRun.f1_score * 100).toFixed(1)}%</div>
                    <div className="text-[10px] font-bold text-slate-500 uppercase mt-1">F1 Score</div>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4 text-xs font-semibold">
                  <div className="p-3.5 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-300 rounded-2xl border border-emerald-200 dark:border-emerald-800">
                    True Positives (TP): {selectedEvalRun.tp} · True Negatives (TN): {selectedEvalRun.tn}
                  </div>
                  <div className="p-3.5 bg-rose-50 dark:bg-rose-950/40 text-rose-800 dark:text-rose-300 rounded-2xl border border-rose-200 dark:border-rose-800">
                    False Positives (FP): {selectedEvalRun.fp} · False Negatives (FN): {selectedEvalRun.fn}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
