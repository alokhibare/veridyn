"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

type PhotoRecord = {
  id: string;
  label: string;
  reference_code: string | null;
  category: string;
  notes: string | null;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  content_hash: string;
  width: number | null;
  height: number | null;
  image_url: string;
  created_at: string;
};

type PhotoCheckResult = {
  check_id: string;
  present_in_database: boolean;
  verdict: "PRESENT" | "NOT_PRESENT";
  match_type: "EXACT_HASH" | "VISUAL_MATCH" | "NOT_FOUND";
  confidence_score: number;
  database_count: number;
  message: string;
  uploaded_file: {
    file_name: string;
    file_size_bytes: number;
    content_hash: string;
    width: number;
    height: number;
  };
  matched_photo: PhotoRecord | null;
  closest_candidate: {
    id: string;
    label: string;
    reference_code: string | null;
    confidence_score: number;
    reason: string;
  } | null;
  signals: {
    sha256_match: boolean;
    visual_similarity: number;
    keypoint_inliers: number | null;
    aligned_ncc: number;
    regional_consistency: number;
    dhash_similarity: number;
    reason: string;
  };
  checked_at: string;
};

type CheckHistoryItem = {
  id: string;
  uploaded_filename: string;
  uploaded_hash: string;
  present_in_database: boolean;
  match_type: string;
  confidence_score: number;
  matched_label: string | null;
  created_at: string;
};

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";
const apiOrigin = apiBase.replace(/\/api\/v1\/?$/, "");

export default function Home() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<PhotoCheckResult | null>(null);

  const [dbPhotos, setDbPhotos] = useState<PhotoRecord[]>([]);
  const [history, setHistory] = useState<CheckHistoryItem[]>([]);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  useEffect(() => {
    void loadDashboardData();
  }, []);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [selectedFile]);

  async function loadDashboardData() {
    try {
      const [photosRes, historyRes] = await Promise.all([
        fetch(`${apiBase}/photos`),
        fetch(`${apiBase}/photos/checks/history?limit=8`),
      ]);
      if (photosRes.ok) {
        const data = await photosRes.json();
        setDbPhotos(data.items || []);
        setBackendOnline(true);
      } else {
        setBackendOnline(false);
      }
      if (historyRes.ok) {
        const hData = await historyRes.json();
        setHistory(hData.items || []);
      }
    } catch {
      setBackendOnline(false);
    }
  }

  function handleSelectFile(file: File | null) {
    setSelectedFile(file);
    setResult(null);
    setError("");
  }

  async function handleCheckPhoto(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedFile) {
      setError("Please select one photo file to check against the database.");
      return;
    }
    setLoading(true);
    setError("");
    setResult(null);

    const form = new FormData();
    form.append("file", selectedFile);

    try {
      const res = await fetch(`${apiBase}/photos/check`, {
        method: "POST",
        body: form,
      });
      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail ?? "Photo check failed.");
      }
      setResult(payload);
      void loadDashboardData();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not check photo.";
      if (msg.includes("Failed to fetch") || msg.includes("NetworkError")) {
        setError("Unable to reach the backend API server. Make sure the FastAPI backend is running on port 8000.");
      } else {
        setError(msg);
      }
    } finally {
      setLoading(false);
    }
  }

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-slide-up">
        {/* Header Hero */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div>
              <div className="inline-flex items-center space-x-2 px-3.5 py-1 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800/80 rounded-full text-xs font-bold text-purple-700 dark:text-purple-300 mb-3">
                <span className="w-2 h-2 rounded-full bg-purple-600 animate-pulse"></span>
                <span>Local Reference Photo Database • Self-Contained Verification</span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
                Photo Database Presence Checker
              </h1>
              <p className="text-sm text-slate-600 dark:text-slate-400 mt-1.5 max-w-2xl leading-relaxed">
                Upload a single photo or ID image below to verify whether it is present in the stored reference database using cryptographic SHA-256 hashing and visual alignment matching.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3 min-w-[260px]">
              <Link
                href="/database"
                className="p-4 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80 hover:border-purple-400 rounded-2xl text-center transition-all group"
              >
                <div className="text-3xl font-black text-purple-600 dark:text-purple-400 group-hover:scale-105 transition-transform">
                  {dbPhotos.length}
                </div>
                <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mt-1">
                  Photos in Database →
                </div>
              </Link>
              <div className="p-4 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80 rounded-2xl text-center">
                <div className="text-3xl font-black text-emerald-600 dark:text-emerald-400">
                  {history.filter((h) => h.present_in_database).length}
                </div>
                <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mt-1">
                  Matches Found
                </div>
              </div>
            </div>
          </div>
        </div>

        {backendOnline === false && (
          <div className="p-4 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-2xl text-xs font-semibold text-amber-800 dark:text-amber-300">
            Backend API is currently unreachable at <span className="font-mono">{apiBase}</span>. Start the FastAPI server to check and manage photos.
          </div>
        )}

        {/* Single File Upload + Verification Output */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* ONLY ONE UPLOAD FILE SECTION */}
          <div className="lg:col-span-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs h-fit space-y-6">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 className="text-base font-bold text-slate-900 dark:text-white">Upload Photo to Check</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Select one file to check if it exists in the database.
                </p>
              </div>
              <Link
                href="/database"
                className="text-xs font-bold text-purple-600 dark:text-purple-400 hover:underline shrink-0"
              >
                Manage DB →
              </Link>
            </div>

            <form onSubmit={handleCheckPhoto} className="space-y-5">
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragActive(false);
                  if (e.dataTransfer.files?.[0]) {
                    handleSelectFile(e.dataTransfer.files[0]);
                  }
                }}
                className={`p-6 border-2 border-dashed rounded-2xl text-center transition-all ${
                  dragActive
                    ? "border-purple-500 bg-purple-50 dark:bg-purple-950/40 scale-[1.01]"
                    : "border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 hover:border-purple-400"
                }`}
              >
                <input
                  type="file"
                  id="photo-check-upload"
                  accept="image/*"
                  onChange={(e) => handleSelectFile(e.target.files?.[0] || null)}
                  className="hidden"
                />

                {previewUrl && selectedFile ? (
                  <div className="space-y-3">
                    <div className="relative rounded-xl overflow-hidden border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 max-h-56 flex items-center justify-center">
                      <img
                        src={previewUrl}
                        alt={selectedFile.name}
                        className="max-h-56 w-auto object-contain"
                      />
                    </div>
                    <div className="flex items-center justify-between text-xs px-1">
                      <div className="text-left truncate pr-2">
                        <div className="font-bold text-slate-800 dark:text-slate-200 truncate">{selectedFile.name}</div>
                        <div className="text-[11px] text-slate-400">{formatBytes(selectedFile.size)}</div>
                      </div>
                      <div className="flex items-center gap-2 shrink-0">
                        <label
                          htmlFor="photo-check-upload"
                          className="px-2.5 py-1 rounded-lg bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold cursor-pointer hover:bg-slate-300 dark:hover:bg-slate-600"
                        >
                          Replace
                        </label>
                        <button
                          type="button"
                          onClick={() => handleSelectFile(null)}
                          className="px-2.5 py-1 rounded-lg bg-rose-100 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 font-semibold hover:bg-rose-200"
                        >
                          Clear
                        </button>
                      </div>
                    </div>
                  </div>
                ) : (
                  <label htmlFor="photo-check-upload" className="cursor-pointer space-y-2 block py-4">
                    <div className="w-12 h-12 rounded-2xl bg-purple-100 dark:bg-purple-950/80 text-purple-600 dark:text-purple-300 flex items-center justify-center text-2xl mx-auto">
                      📷
                    </div>
                    <div className="text-sm font-bold text-slate-800 dark:text-slate-200">
                      Drop photo here or click to browse
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Supports JPG, JPEG, PNG, WEBP, BMP, TIFF (up to 10MB)
                    </div>
                  </label>
                )}
              </div>

              {error && (
                <div className="p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-400 rounded-xl text-xs font-semibold">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading || !selectedFile}
                className="w-full py-3.5 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 text-white font-bold rounded-xl text-xs uppercase tracking-wider transition-all shadow-md flex items-center justify-center gap-2"
              >
                {loading ? (
                  <>
                    <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></span>
                    <span>Checking Database...</span>
                  </>
                ) : (
                  <span>Check Presence in Database →</span>
                )}
              </button>
            </form>

            {/* Recent Check History */}
            <div className="pt-4 border-t border-slate-200 dark:border-slate-800 space-y-3">
              <h3 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                Recent Database Checks
              </h3>
              {history.length === 0 ? (
                <div className="text-xs text-slate-400 italic">No checks recorded yet.</div>
              ) : (
                <div className="space-y-2 max-h-52 overflow-y-auto pr-1">
                  {history.map((item) => (
                    <div
                      key={item.id}
                      className="p-2.5 bg-slate-50 dark:bg-slate-800/60 rounded-xl border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs gap-2"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold text-slate-800 dark:text-slate-200 truncate">
                          {item.uploaded_filename}
                        </div>
                        <div className="text-[10px] text-slate-400 truncate">
                          {item.present_in_database
                            ? `Matched: ${item.matched_label || "Database Photo"}`
                            : "No matching record"}
                        </div>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase shrink-0 ${
                          item.present_in_database
                            ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300"
                            : "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300"
                        }`}
                      >
                        {item.present_in_database ? `PRESENT (${item.confidence_score.toFixed(0)}%)` : "NOT PRESENT"}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Result Display Column */}
          <div className="lg:col-span-7 space-y-6">
            {result ? (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs space-y-6 animate-scale-in">
                {/* Verdict Banner */}
                <div
                  className={`p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
                    result.present_in_database
                      ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800"
                      : "bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800"
                  }`}
                >
                  <div className="flex items-start gap-3.5">
                    <div
                      className={`w-11 h-11 rounded-2xl flex items-center justify-center text-xl font-black shrink-0 ${
                        result.present_in_database
                          ? "bg-emerald-500 text-white"
                          : "bg-rose-500 text-white"
                      }`}
                    >
                      {result.present_in_database ? "✓" : "✕"}
                    </div>
                    <div>
                      <div
                        className={`text-lg font-extrabold tracking-tight ${
                          result.present_in_database
                            ? "text-emerald-900 dark:text-emerald-200"
                            : "text-rose-900 dark:text-rose-200"
                        }`}
                      >
                        {result.present_in_database ? "PRESENT IN DATABASE" : "NOT PRESENT IN DATABASE"}
                      </div>
                      <p
                        className={`text-xs mt-0.5 font-medium ${
                          result.present_in_database
                            ? "text-emerald-700 dark:text-emerald-300"
                            : "text-rose-700 dark:text-rose-300"
                        }`}
                      >
                        {result.message}
                      </p>
                    </div>
                  </div>

                  <div className="text-left sm:text-right shrink-0">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      {result.match_type === "EXACT_HASH"
                        ? "Exact File Match"
                        : result.match_type === "VISUAL_MATCH"
                        ? "Visual Match Confidence"
                        : "Best Candidate Score"}
                    </div>
                    <div
                      className={`text-2xl font-black ${
                        result.present_in_database
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-rose-600 dark:text-rose-400"
                      }`}
                    >
                      {result.confidence_score.toFixed(1)}%
                    </div>
                  </div>
                </div>

                {/* Side-by-side Image Comparison */}
                <div className={`grid grid-cols-1 ${result.matched_photo ? "md:grid-cols-2" : ""} gap-4`}>
                  <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 space-y-2.5">
                    <div className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                      Uploaded Photo
                    </div>
                    {previewUrl && (
                      <div className="rounded-xl overflow-hidden bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 h-48 flex items-center justify-center">
                        <img src={previewUrl} alt="Uploaded" className="max-h-48 w-auto object-contain" />
                      </div>
                    )}
                    <div className="text-xs space-y-1 text-slate-600 dark:text-slate-400">
                      <div className="truncate"><span className="font-semibold">File:</span> {result.uploaded_file.file_name}</div>
                      <div><span className="font-semibold">Dimensions:</span> {result.uploaded_file.width} × {result.uploaded_file.height}px</div>
                      <div className="font-mono text-[11px] truncate"><span className="font-sans font-semibold">SHA-256:</span> {result.uploaded_file.content_hash.slice(0, 20)}...</div>
                    </div>
                  </div>

                  {result.matched_photo && (
                    <div className="p-4 rounded-2xl bg-emerald-50/40 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-800/60 space-y-2.5">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-emerald-800 dark:text-emerald-300 uppercase tracking-wider">
                          Matched Database Record
                        </span>
                        {result.matched_photo.reference_code && (
                          <span className="px-2 py-0.5 rounded-md bg-emerald-100 dark:bg-emerald-900/70 text-emerald-800 dark:text-emerald-200 font-mono text-[10px] font-bold">
                            {result.matched_photo.reference_code}
                          </span>
                        )}
                      </div>
                      <div className="rounded-xl overflow-hidden bg-white dark:bg-slate-900 border border-emerald-200 dark:border-emerald-800/60 h-48 flex items-center justify-center">
                        <img
                          src={`${apiOrigin}${result.matched_photo.image_url}`}
                          alt={result.matched_photo.label}
                          className="max-h-48 w-auto object-contain"
                        />
                      </div>
                      <div className="text-xs space-y-1 text-slate-700 dark:text-slate-300">
                        <div className="font-bold text-sm text-slate-900 dark:text-white">{result.matched_photo.label}</div>
                        <div><span className="font-semibold">Category:</span> {result.matched_photo.category}</div>
                        <div className="font-mono text-[11px] truncate"><span className="font-sans font-semibold">SHA-256:</span> {result.matched_photo.content_hash.slice(0, 20)}...</div>
                      </div>
                    </div>
                  )}
                </div>

                {/* Closest Candidate Info if NOT_PRESENT */}
                {!result.present_in_database && result.closest_candidate && (
                  <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 text-xs space-y-1">
                    <div className="font-bold text-slate-800 dark:text-slate-200">
                      Closest Non-Matching Record: {result.closest_candidate.label}
                      {result.closest_candidate.reference_code ? ` (${result.closest_candidate.reference_code})` : ""} — {result.closest_candidate.confidence_score.toFixed(1)}%
                    </div>
                    <div className="text-slate-500 dark:text-slate-400">{result.closest_candidate.reason}</div>
                  </div>
                )}

                {/* Verification Signal Breakdown */}
                <div className="space-y-3 pt-2 border-t border-slate-200 dark:border-slate-800">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                      Verification Signal Breakdown
                    </h3>
                    <span className="text-[11px] text-slate-400">Checked against {result.database_count} DB photos</span>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                      <div className="text-[10px] font-bold text-slate-400 uppercase">SHA-256 Hash</div>
                      <div className={`text-sm font-extrabold mt-0.5 ${result.signals.sha256_match ? "text-emerald-600 dark:text-emerald-400" : "text-slate-700 dark:text-slate-300"}`}>
                        {result.signals.sha256_match ? "Exact Match" : "Different"}
                      </div>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                      <div className="text-[10px] font-bold text-slate-400 uppercase">Aligned NCC</div>
                      <div className="text-sm font-extrabold text-slate-900 dark:text-white mt-0.5">
                        {result.signals.aligned_ncc.toFixed(1)}%
                      </div>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                      <div className="text-[10px] font-bold text-slate-400 uppercase">Region Match</div>
                      <div className="text-sm font-extrabold text-slate-900 dark:text-white mt-0.5">
                        {result.signals.regional_consistency.toFixed(1)}%
                      </div>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                      <div className="text-[10px] font-bold text-slate-400 uppercase">ORB Inliers</div>
                      <div className="text-sm font-extrabold text-slate-900 dark:text-white mt-0.5">
                        {result.signals.keypoint_inliers ?? "N/A"}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-8 sm:p-10 shadow-xs space-y-6">
                <div className="text-center space-y-2 py-4">
                  <div className="w-14 h-14 rounded-2xl bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-400 flex items-center justify-center text-2xl font-bold mx-auto">
                    🔍
                  </div>
                  <h3 className="text-lg font-extrabold text-slate-900 dark:text-white">
                    Ready to Check Photo Presence
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto leading-relaxed">
                    Upload one photo on the left to verify whether it matches any photo currently stored in the database.
                  </p>
                </div>

                {/* Preview strip of photos currently in the database */}
                <div className="pt-5 border-t border-slate-200 dark:border-slate-800 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                      Currently Stored in Database ({dbPhotos.length})
                    </span>
                    <Link
                      href="/database"
                      className="text-xs font-bold text-purple-600 dark:text-purple-400 hover:underline"
                    >
                      + Add / Manage Photos
                    </Link>
                  </div>

                  {dbPhotos.length === 0 ? (
                    <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/40 border border-dashed border-slate-300 dark:border-slate-700 text-center text-xs text-slate-500">
                      No photos in database yet.{" "}
                      <Link href="/database" className="text-purple-600 font-bold hover:underline">
                        Add photos now →
                      </Link>
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {dbPhotos.slice(0, 4).map((photo) => (
                        <div
                          key={photo.id}
                          className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 flex items-center gap-3"
                        >
                          <img
                            src={`${apiOrigin}${photo.image_url}`}
                            alt={photo.label}
                            className="w-16 h-12 rounded-lg object-cover border border-slate-200 dark:border-slate-700 shrink-0 bg-white"
                          />
                          <div className="min-w-0">
                            <div className="text-xs font-bold text-slate-900 dark:text-white truncate">
                              {photo.label}
                            </div>
                            <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                              {photo.reference_code ? `ID: ${photo.reference_code} • ` : ""}
                              {photo.category}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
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
