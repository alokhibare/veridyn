"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

type AuthUser = {
  user_id: string;
  username: string;
  role: "OFFICER" | "ADMIN";
};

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

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";
const apiOrigin = apiBase.replace(/\/api\/v1\/?$/, "");

function ProtectedPhotoThumb({ imageUrl, alt, token }: { imageUrl: string; alt: string; token: string }) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    fetch(`${apiOrigin}${imageUrl}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => (res.ok ? res.blob() : null))
      .then((blob) => {
        if (active && blob) {
          objectUrl = URL.createObjectURL(blob);
          setSrc(objectUrl);
        }
      })
      .catch(() => undefined);

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [imageUrl, token]);

  if (!src) {
    return <div className="text-[11px] text-slate-400">Loading preview...</div>;
  }
  return <img src={src} alt={alt} className="max-h-44 w-auto object-contain rounded-lg" />;
}

export default function StoragePortalPage() {
  const [token, setToken] = useState<string | null>(null);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authReady, setAuthReady] = useState(false);

  // Login form
  const [loginName, setLoginName] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");

  // Portal database state
  const [photos, setPhotos] = useState<PhotoRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");

  // Add photo form
  const [files, setFiles] = useState<File[]>([]);
  const [label, setLabel] = useState("");
  const [referenceCode, setReferenceCode] = useState("");
  const [category, setCategory] = useState("Identity Card");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [formSuccess, setFormSuccess] = useState("");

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

  const loadPhotos = useCallback(
    async (query = search, authToken = token) => {
      if (!authToken) return;
      setLoading(true);
      try {
        const qs = query.trim() ? `?search=${encodeURIComponent(query.trim())}` : "";
        const res = await fetch(`${apiBase}/photos${qs}`, {
          headers: { Authorization: `Bearer ${authToken}` },
        });
        if (res.status === 401 || res.status === 403) {
          sessionStorage.removeItem("screening_access_token");
          sessionStorage.removeItem("screening_user");
          setToken(null);
          setAuthUser(null);
          setLoginError("Administrator authentication required for portal access.");
          return;
        }
        if (res.ok) {
          const data = await res.json();
          setPhotos(data.items || []);
        }
      } catch (err) {
        console.error("Failed to fetch stored photos", err);
      } finally {
        setLoading(false);
      }
    },
    [search, token]
  );

  useEffect(() => {
    if (authReady && token) {
      void loadPhotos("", token);
    }
  }, [authReady, token, loadPhotos]);

  async function handleLogin(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoginLoading(true);
    setLoginError("");
    try {
      const res = await fetch(`${apiBase}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: loginName, password: loginPassword }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.detail ?? "Invalid administrator credentials.");
      if (payload.user?.role !== "ADMIN") {
        throw new Error("Administrator clearance is required to access the storage portal.");
      }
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

  function handleLogout() {
    sessionStorage.removeItem("screening_access_token");
    sessionStorage.removeItem("screening_user");
    setToken(null);
    setAuthUser(null);
    setPhotos([]);
  }

  async function handleAddPhotos(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!token) return;
    if (files.length === 0) {
      setFormError("Please select at least one photo to store.");
      return;
    }
    setSubmitting(true);
    setFormError("");
    setFormSuccess("");

    const form = new FormData();
    for (const f of files) {
      form.append("files", f);
    }
    if (label.trim()) form.append("label", label.trim());
    if (referenceCode.trim()) form.append("reference_code", referenceCode.trim());
    form.append("category", category);
    if (notes.trim()) form.append("notes", notes.trim());

    try {
      const res = await fetch(`${apiBase}/photos`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      });
      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail ?? "Failed to store photo(s).");
      }
      const addedCount = payload.total_added || 0;
      const skippedCount = payload.skipped?.length || 0;
      setFormSuccess(
        `Stored ${addedCount} photo${addedCount === 1 ? "" : "s"} in database.${
          skippedCount > 0 ? ` (${skippedCount} duplicate skipped)` : ""
        }`
      );
      setFiles([]);
      setLabel("");
      setReferenceCode("");
      setNotes("");
      const input = document.getElementById("portal-photo-upload") as HTMLInputElement | null;
      if (input) input.value = "";
      await loadPhotos(search, token);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(photoId: string, photoLabel: string) {
    if (!token) return;
    try {
      const res = await fetch(`${apiBase}/photos/${photoId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        setFormSuccess(`Removed '${photoLabel}' from database.`);
        await loadPhotos(search, token);
      }
    } catch (err) {
      console.error(err);
    }
  }

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  if (!authReady) return null;

  if (!token || !authUser) {
    return (
      <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
        <Navbar />
        <main className="flex-1 flex items-center justify-center p-4">
          <div className="max-w-md w-full bg-white dark:bg-slate-900 rounded-3xl shadow-2xl border border-slate-200 dark:border-slate-800 p-8 space-y-6 animate-scale-in">
            <div className="flex items-center space-x-3.5">
              <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-purple-600 via-indigo-600 to-purple-800 flex items-center justify-center text-white font-extrabold text-2xl shadow-lg">
                🔐
              </div>
              <div>
                <h1 className="text-xl font-extrabold text-slate-900 dark:text-white tracking-tight">
                  Database Storage Portal
                </h1>
                <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                  Administrator sign-in required
                </p>
              </div>
            </div>

            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                  Admin Email / ID
                </label>
                <input
                  type="text"
                  value={loginName}
                  onChange={(e) => setLoginName(e.target.value)}
                  required
                  className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-600"
                  placeholder="admin@domain.com"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                  Passkey
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    required
                    className="w-full px-4 py-2.5 pr-11 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-600"
                    placeholder="••••••••"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 p-1"
                  >
                    {showPassword ? "👁️" : "🙈"}
                  </button>
                </div>
              </div>

              {loginError && (
                <div className="p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-400 rounded-xl text-xs font-semibold">
                  {loginError}
                </div>
              )}

              <button
                type="submit"
                disabled={loginLoading}
                className="w-full py-3 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 text-white font-bold rounded-xl text-sm shadow-md transition-all"
              >
                {loginLoading ? "Authenticating..." : "Unlock Storage Portal →"}
              </button>
            </form>

            <div className="text-center">
              <Link href="/" className="text-xs font-semibold text-slate-500 hover:text-purple-600">
                ← Return to Verification
              </Link>
            </div>
          </div>
        </main>
        <Footer />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-slide-up">
        {/* Header */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center space-x-2 px-3 py-1 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800/80 rounded-full text-xs font-bold text-purple-700 dark:text-purple-300 mb-2">
              <span>Protected Storage Portal • {authUser.username}</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
              Photo Database ({photos.length})
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
              Store reference photos in the database or manage existing records.
            </p>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            <Link
              href="/"
              className="px-4 py-2.5 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 font-bold rounded-xl text-xs transition-colors"
            >
              ← Public Verification
            </Link>
            <button
              type="button"
              onClick={handleLogout}
              className="px-4 py-2.5 bg-rose-50 dark:bg-rose-950/50 hover:bg-rose-100 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800 font-bold rounded-xl text-xs transition-colors"
            >
              Lock Portal
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Add Photos Form */}
          <div className="lg:col-span-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs h-fit space-y-5">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Store Photos in Database</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Upload one or multiple reference photos.
              </p>
            </div>

            <form onSubmit={handleAddPhotos} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                  Photo File(s) <span className="text-rose-500">*</span>
                </label>
                <input
                  id="portal-photo-upload"
                  type="file"
                  accept="image/*"
                  multiple
                  onChange={(e) => {
                    setFiles(Array.from(e.target.files || []));
                    setFormError("");
                    setFormSuccess("");
                  }}
                  className="w-full text-xs text-slate-600 dark:text-slate-400 file:mr-3 file:py-2.5 file:px-4 file:rounded-xl file:border-0 file:text-xs file:font-bold file:bg-purple-50 dark:file:bg-purple-950/60 file:text-purple-700 dark:file:text-purple-300 hover:file:bg-purple-100 cursor-pointer"
                />
                {files.length > 0 && (
                  <div className="mt-2 text-[11px] font-semibold text-purple-600 dark:text-purple-400">
                    {files.length} file{files.length > 1 ? "s" : ""} selected:{" "}
                    {files.map((f) => f.name).join(", ")}
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                  Label / Person Name
                </label>
                <input
                  type="text"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  placeholder="e.g. Aditya Sharma (optional)"
                  className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-medium text-slate-900 dark:text-white focus:ring-2 focus:ring-purple-600"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    Reference ID
                  </label>
                  <input
                    type="text"
                    value={referenceCode}
                    onChange={(e) => setReferenceCode(e.target.value)}
                    placeholder="e.g. A7401B2C"
                    disabled={files.length > 1}
                    className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-medium text-slate-900 dark:text-white disabled:opacity-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    Category
                  </label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    className="w-full px-3 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-medium text-slate-900 dark:text-white"
                  >
                    <option value="Identity Card">Identity Card</option>
                    <option value="Passport">Passport</option>
                    <option value="Portrait">Portrait</option>
                    <option value="Driver License">Driver License</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                  Notes
                </label>
                <textarea
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional description or metadata..."
                  className="w-full px-3.5 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white"
                />
              </div>

              {formError && (
                <div className="p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-400 rounded-xl text-xs font-semibold">
                  {formError}
                </div>
              )}

              {formSuccess && (
                <div className="p-3 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 rounded-xl text-xs font-semibold">
                  {formSuccess}
                </div>
              )}

              <button
                type="submit"
                disabled={submitting || files.length === 0}
                className="w-full py-3 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 text-white font-bold rounded-xl text-xs uppercase tracking-wider shadow-md transition-all"
              >
                {submitting ? "Storing in Database..." : "+ Store Photo(s)"}
              </button>
            </form>
          </div>

          {/* Stored Photos Gallery */}
          <div className="lg:col-span-8 space-y-4">
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  void loadPhotos(e.target.value, token);
                }}
                placeholder="Search stored records by name, reference ID, filename, or hash..."
                className="w-full px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-purple-600"
              />
            </div>

            {loading ? (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-12 text-center text-xs text-slate-400">
                Loading stored records...
              </div>
            ) : photos.length === 0 ? (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-12 text-center space-y-2">
                <div className="text-3xl">🖼️</div>
                <div className="text-sm font-bold text-slate-800 dark:text-slate-200">No Photos Found</div>
                <div className="text-xs text-slate-500">Use the form on the left to store photos in the database.</div>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {photos.map((photo) => (
                  <div
                    key={photo.id}
                    className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-hidden shadow-xs flex flex-col justify-between"
                  >
                    <div className="bg-slate-100 dark:bg-slate-950 h-48 flex items-center justify-center p-2 border-b border-slate-200 dark:border-slate-800">
                      <ProtectedPhotoThumb imageUrl={photo.image_url} alt={photo.label} token={token} />
                    </div>
                    <div className="p-4 space-y-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white truncate">
                            {photo.label}
                          </h3>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                            {photo.file_name}
                          </div>
                        </div>
                        {photo.reference_code && (
                          <span className="px-2 py-0.5 rounded-md bg-purple-100 dark:bg-purple-950 text-purple-700 dark:text-purple-300 font-mono text-[10px] font-bold shrink-0">
                            {photo.reference_code}
                          </span>
                        )}
                      </div>

                      {photo.notes && (
                        <p className="text-xs text-slate-600 dark:text-slate-400 line-clamp-2">{photo.notes}</p>
                      )}

                      <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 dark:border-slate-800 text-[11px] text-slate-400">
                        <span>
                          {photo.width}×{photo.height} • {formatBytes(photo.file_size_bytes)}
                        </span>
                        <button
                          type="button"
                          onClick={() => handleDelete(photo.id, photo.label)}
                          className="px-2.5 py-1 rounded-lg text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 font-bold transition-colors"
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
