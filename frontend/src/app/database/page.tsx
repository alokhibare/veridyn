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

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";
const apiOrigin = apiBase.replace(/\/api\/v1\/?$/, "");

export default function PhotoDatabasePage() {
  const [photos, setPhotos] = useState<PhotoRecord[]>([]);
  const [loading, setLoading] = useState(true);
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
    void loadPhotos();
  }, []);

  async function loadPhotos(query = search) {
    setLoading(true);
    try {
      const qs = query.trim() ? `?search=${encodeURIComponent(query.trim())}` : "";
      const res = await fetch(`${apiBase}/photos${qs}`);
      if (res.ok) {
        const data = await res.json();
        setPhotos(data.items || []);
      }
    } catch (err) {
      console.error("Failed to fetch photo database", err);
    } finally {
      setLoading(false);
    }
  }

  async function handleAddPhotos(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (files.length === 0) {
      setFormError("Please select at least one photo to add to the database.");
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
        body: form,
      });
      const payload = await res.json();
      if (!res.ok) {
        throw new Error(payload.detail ?? "Failed to add photo(s) to database.");
      }
      const addedCount = payload.total_added || 0;
      const skippedCount = payload.skipped?.length || 0;
      setFormSuccess(
        `Added ${addedCount} photo${addedCount === 1 ? "" : "s"} to database.${
          skippedCount > 0 ? ` (${skippedCount} duplicate skipped)` : ""
        }`
      );
      setFiles([]);
      setLabel("");
      setReferenceCode("");
      setNotes("");
      const input = document.getElementById("db-photo-upload") as HTMLInputElement | null;
      if (input) input.value = "";
      await loadPhotos();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to upload photos.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(photoId: string, photoLabel: string) {
    try {
      const res = await fetch(`${apiBase}/photos/${photoId}`, { method: "DELETE" });
      if (res.ok) {
        setFormSuccess(`Removed '${photoLabel}' from database.`);
        await loadPhotos();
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

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-slide-up">
        {/* Header */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center space-x-2 px-3 py-1 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800/80 rounded-full text-xs font-bold text-purple-700 dark:text-purple-300 mb-2">
              <span>Reference Photo Registry</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
              Photo Database ({photos.length})
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
              Add reference photos or identity card images to the local database, or remove existing entries.
            </p>
          </div>
          <Link
            href="/"
            className="px-5 py-3 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 text-white font-bold rounded-xl text-xs uppercase tracking-wider shadow-md shrink-0 text-center"
          >
            ← Go to Single Photo Checker
          </Link>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Add Photos Form */}
          <div className="lg:col-span-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs h-fit space-y-5">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Add Photos to Database</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Upload one or multiple photos to store as reference records.
              </p>
            </div>

            <form onSubmit={handleAddPhotos} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                  Photo File(s) <span className="text-rose-500">*</span>
                </label>
                <input
                  id="db-photo-upload"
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
                {submitting ? "Saving to Database..." : "+ Add Photo(s) to Database"}
              </button>
            </form>
          </div>

          {/* Stored Photos Gallery */}
          <div className="lg:col-span-8 space-y-4">
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 flex flex-col sm:flex-row gap-3 items-center justify-between">
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  void loadPhotos(e.target.value);
                }}
                placeholder="Search stored photos by name, reference ID, filename, or hash..."
                className="w-full px-4 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-purple-600"
              />
            </div>

            {loading ? (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-12 text-center text-xs text-slate-400">
                Loading stored database photos...
              </div>
            ) : photos.length === 0 ? (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-12 text-center space-y-2">
                <div className="text-3xl">🖼️</div>
                <div className="text-sm font-bold text-slate-800 dark:text-slate-200">No Photos Found</div>
                <div className="text-xs text-slate-500">Add photos using the form on the left to populate the database.</div>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {photos.map((photo) => (
                  <div
                    key={photo.id}
                    className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl overflow-hidden shadow-xs flex flex-col justify-between"
                  >
                    <div className="bg-slate-100 dark:bg-slate-950 h-48 flex items-center justify-center p-2 border-b border-slate-200 dark:border-slate-800">
                      <img
                        src={`${apiOrigin}${photo.image_url}`}
                        alt={photo.label}
                        className="max-h-44 w-auto object-contain rounded-lg"
                      />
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
