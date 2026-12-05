"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

type VerificationResult = {
  check_id: string;
  verified: boolean;
  verdict: "VERIFIED" | "NOT_VERIFIED";
  match_type: "EXACT_HASH" | "VISUAL_MATCH" | "NOT_FOUND";
  confidence_score: number;
  message: string;
  uploaded_file: {
    file_name: string;
    file_size_bytes: number;
    content_hash: string;
    width: number;
    height: number;
  };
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

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

export default function Home() {
  const [intakeMode, setIntakeMode] = useState<"upload" | "scanner">("upload");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);

  // Camera scanner state
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [facingMode, setFacingMode] = useState<"environment" | "user">("environment");

  // Verification request state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<VerificationResult | null>(null);

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
  }, []);

  useEffect(() => {
    return () => {
      stopCamera();
    };
  }, [stopCamera]);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [selectedFile]);

  const startCamera = async (mode: "environment" | "user" = facingMode) => {
    setCameraError("");
    stopCamera();

    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setCameraError("Live camera scanner is not supported in this browser. Use the mobile camera capture or Upload File.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: mode },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      streamRef.current = stream;
      setCameraActive(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          void videoRef.current.play().catch(() => undefined);
        }
      }, 50);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Camera access denied.";
      setCameraError(`Unable to start camera (${msg}). Allow camera permission or use Upload File.`);
      setCameraActive(false);
    }
  };

  const handleModeSwitch = (mode: "upload" | "scanner") => {
    setIntakeMode(mode);
    setError("");
    if (mode === "scanner") {
      if (!selectedFile) {
        void startCamera(facingMode);
      }
    } else {
      stopCamera();
    }
  };

  const captureScan = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas) return;

    const width = video.videoWidth || 1280;
    const height = video.videoHeight || 720;
    canvas.width = width;
    canvas.height = height;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, width, height);

    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const scannedFile = new File([blob], `scanned-document-${Date.now()}.jpg`, {
          type: "image/jpeg",
        });
        setSelectedFile(scannedFile);
        setResult(null);
        setError("");
        stopCamera();
      },
      "image/jpeg",
      0.95
    );
  };

  const handleSelectFile = (file: File | null) => {
    setSelectedFile(file);
    setResult(null);
    setError("");
    if (file) {
      stopCamera();
    }
  };

  const handleVerify = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedFile) {
      setError("Please upload or scan a document image to verify.");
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
        throw new Error(payload.detail ?? "Document verification failed.");
      }
      setResult(payload);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not verify document.";
      if (msg.includes("Failed to fetch") || msg.includes("NetworkError")) {
        setError("Unable to connect to verification service. Please try again shortly.");
      } else {
        setError(msg);
      }
    } finally {
      setLoading(false);
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-slide-up">
        {/* Header Hero */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs">
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            Document Verification
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1.5 max-w-2xl leading-relaxed">
            Upload an image file or scan a physical document with your camera to verify its authenticity.
          </p>
        </div>

        {/* Single Intake & Results Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
          {/* Single File Upload + Scanner Section */}
          <div className="lg:col-span-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs h-fit space-y-5">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">Document Intake</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Choose to upload a file or scan a physical document directly.
              </p>
            </div>

            {/* Mode Switcher */}
            <div className="grid grid-cols-2 gap-2 p-1 bg-slate-100 dark:bg-slate-800 rounded-2xl">
              <button
                type="button"
                onClick={() => handleModeSwitch("upload")}
                className={`py-2 px-3 rounded-xl text-xs font-bold transition-all ${
                  intakeMode === "upload"
                    ? "bg-white dark:bg-slate-900 text-purple-700 dark:text-purple-300 shadow-xs"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
                }`}
              >
                📁 Upload File
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch("scanner")}
                className={`py-2 px-3 rounded-xl text-xs font-bold transition-all ${
                  intakeMode === "scanner"
                    ? "bg-white dark:bg-slate-900 text-purple-700 dark:text-purple-300 shadow-xs"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
                }`}
              >
                📷 Scan Document
              </button>
            </div>

            <form onSubmit={handleVerify} className="space-y-5">
              {/* Hidden canvas for camera snapshot */}
              <canvas ref={canvasRef} className="hidden" />

              {previewUrl && selectedFile ? (
                <div className="p-4 border-2 border-purple-300 dark:border-purple-800 bg-purple-50/30 dark:bg-purple-950/20 rounded-2xl space-y-3">
                  <div className="rounded-xl overflow-hidden border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 max-h-56 flex items-center justify-center">
                    <img
                      src={previewUrl}
                      alt={selectedFile.name}
                      className="max-h-56 w-auto object-contain"
                    />
                  </div>
                  <div className="flex items-center justify-between text-xs px-1">
                    <div className="text-left truncate pr-2">
                      <div className="font-bold text-slate-800 dark:text-slate-200 truncate">
                        {selectedFile.name}
                      </div>
                      <div className="text-[11px] text-slate-400">{formatBytes(selectedFile.size)}</div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {intakeMode === "scanner" ? (
                        <button
                          type="button"
                          onClick={() => {
                            handleSelectFile(null);
                            void startCamera(facingMode);
                          }}
                          className="px-2.5 py-1 rounded-lg bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold hover:bg-slate-300 dark:hover:bg-slate-600"
                        >
                          Rescan
                        </button>
                      ) : (
                        <label
                          htmlFor="doc-single-upload"
                          className="px-2.5 py-1 rounded-lg bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold cursor-pointer hover:bg-slate-300 dark:hover:bg-slate-600"
                        >
                          Replace
                        </label>
                      )}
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
              ) : intakeMode === "upload" ? (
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
                  <label htmlFor="doc-single-upload" className="cursor-pointer space-y-2 block py-4">
                    <div className="w-12 h-12 rounded-2xl bg-purple-100 dark:bg-purple-950/80 text-purple-600 dark:text-purple-300 flex items-center justify-center text-2xl mx-auto">
                      📄
                    </div>
                    <div className="text-sm font-bold text-slate-800 dark:text-slate-200">
                      Drop document here or click to browse
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Supports JPG, JPEG, PNG, WEBP, BMP, TIFF (up to 10MB)
                    </div>
                  </label>
                </div>
              ) : (
                <div className="p-4 border-2 border-slate-200 dark:border-slate-700 rounded-2xl bg-slate-950 space-y-3">
                  {cameraActive ? (
                    <>
                      <div className="relative rounded-xl overflow-hidden bg-black aspect-video flex items-center justify-center">
                        <video
                          ref={videoRef}
                          playsInline
                          muted
                          autoPlay
                          className="w-full h-full object-cover"
                        />
                        {/* Document Alignment Guide Overlay */}
                        <div className="pointer-events-none absolute inset-4 border-2 border-dashed border-purple-400/80 rounded-xl">
                          <span className="absolute top-2 left-2 px-2 py-0.5 rounded bg-black/60 text-[10px] font-bold text-purple-200">
                            Align document inside frame
                          </span>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={captureScan}
                          className="flex-1 py-2.5 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-xl text-xs uppercase tracking-wider transition-all"
                        >
                          📸 Capture Scan
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const nextMode = facingMode === "environment" ? "user" : "environment";
                            setFacingMode(nextMode);
                            void startCamera(nextMode);
                          }}
                          className="px-3 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-200 font-bold rounded-xl text-xs"
                          title="Switch Camera"
                        >
                          🔄
                        </button>
                        <button
                          type="button"
                          onClick={stopCamera}
                          className="px-3 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-300 font-bold rounded-xl text-xs"
                        >
                          Stop
                        </button>
                      </div>
                    </>
                  ) : (
                    <div className="py-6 text-center space-y-3">
                      <div className="w-12 h-12 rounded-2xl bg-purple-950/80 text-purple-300 flex items-center justify-center text-2xl mx-auto">
                        📷
                      </div>
                      <div className="text-xs font-semibold text-slate-300 px-2">
                        {cameraError || "Start your camera to scan a physical document directly."}
                      </div>
                      <div className="flex flex-wrap justify-center gap-2">
                        <button
                          type="button"
                          onClick={() => void startCamera(facingMode)}
                          className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-xl text-xs"
                        >
                          Start Live Scanner
                        </button>
                        <label
                          htmlFor="doc-camera-capture"
                          className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 font-bold rounded-xl text-xs cursor-pointer"
                        >
                          Device Camera App
                        </label>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Single hidden file input + mobile camera capture input */}
              <input
                type="file"
                id="doc-single-upload"
                accept="image/*"
                onChange={(e) => handleSelectFile(e.target.files?.[0] || null)}
                className="hidden"
              />
              <input
                type="file"
                id="doc-camera-capture"
                accept="image/*"
                capture="environment"
                onChange={(e) => handleSelectFile(e.target.files?.[0] || null)}
                className="hidden"
              />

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
                    <span>Verifying Document...</span>
                  </>
                ) : (
                  <span>Verify Document →</span>
                )}
              </button>
            </form>
          </div>

          {/* Result Display Column (Zero DB material exposed) */}
          <div className="lg:col-span-7">
            {result ? (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs space-y-6 animate-scale-in">
                {/* Verdict Banner */}
                <div
                  className={`p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
                    result.verified
                      ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800"
                      : "bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800"
                  }`}
                >
                  <div className="flex items-start gap-3.5">
                    <div
                      className={`w-11 h-11 rounded-2xl flex items-center justify-center text-xl font-black shrink-0 ${
                        result.verified
                          ? "bg-emerald-500 text-white"
                          : "bg-rose-500 text-white"
                      }`}
                    >
                      {result.verified ? "✓" : "✕"}
                    </div>
                    <div>
                      <div
                        className={`text-lg font-extrabold tracking-tight ${
                          result.verified
                            ? "text-emerald-900 dark:text-emerald-200"
                            : "text-rose-900 dark:text-rose-200"
                        }`}
                      >
                        {result.verified ? "DOCUMENT VERIFIED" : "NOT VERIFIED"}
                      </div>
                      <p
                        className={`text-xs mt-0.5 font-medium ${
                          result.verified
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
                      Confidence Score
                    </div>
                    <div
                      className={`text-2xl font-black ${
                        result.verified
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-rose-600 dark:text-rose-400"
                      }`}
                    >
                      {result.confidence_score.toFixed(1)}%
                    </div>
                  </div>
                </div>

                {/* Submitted Document Preview */}
                <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 space-y-3">
                  <div className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                    Submitted Document
                  </div>
                  {previewUrl && (
                    <div className="rounded-xl overflow-hidden bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 h-56 flex items-center justify-center">
                      <img src={previewUrl} alt="Submitted document" className="max-h-56 w-auto object-contain" />
                    </div>
                  )}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs text-slate-600 dark:text-slate-400">
                    <div className="truncate">
                      <span className="font-semibold">File:</span> {result.uploaded_file.file_name}
                    </div>
                    <div>
                      <span className="font-semibold">Resolution:</span> {result.uploaded_file.width} ×{" "}
                      {result.uploaded_file.height}px
                    </div>
                    <div className="font-mono text-[11px] truncate">
                      <span className="font-sans font-semibold">Hash:</span>{" "}
                      {result.uploaded_file.content_hash.slice(0, 16)}...
                    </div>
                  </div>
                </div>

                {/* Verification Signal Breakdown */}
                <div className="space-y-3 pt-2 border-t border-slate-200 dark:border-slate-800">
                  <h3 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                    Verification Analysis
                  </h3>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                      <div className="text-[10px] font-bold text-slate-400 uppercase">SHA-256</div>
                      <div
                        className={`text-sm font-extrabold mt-0.5 ${
                          result.signals.sha256_match
                            ? "text-emerald-600 dark:text-emerald-400"
                            : "text-slate-700 dark:text-slate-300"
                        }`}
                      >
                        {result.signals.sha256_match ? "Exact Match" : "Checked"}
                      </div>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                      <div className="text-[10px] font-bold text-slate-400 uppercase">Alignment</div>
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
                      <div className="text-[10px] font-bold text-slate-400 uppercase">Keypoints</div>
                      <div className="text-sm font-extrabold text-slate-900 dark:text-white mt-0.5">
                        {result.signals.keypoint_inliers ?? "Exact"}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-10 text-center shadow-xs flex flex-col items-center justify-center min-h-[420px]">
                <div className="w-16 h-16 rounded-2xl bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-400 flex items-center justify-center text-3xl font-bold mb-4">
                  🔍
                </div>
                <h3 className="text-lg font-extrabold text-slate-900 dark:text-white">
                  Ready for Verification
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mt-1.5 leading-relaxed">
                  Upload a document image or use the live physical document scanner on the left to begin verification.
                </p>
              </div>
            )}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
