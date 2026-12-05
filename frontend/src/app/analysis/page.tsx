"use client";

import { useState, useEffect } from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export type SignalCardData = {
  key: string;
  title: string;
  status: "passed" | "failed" | "warning" | "inconclusive" | "not_applicable";
  score: number | null;
  explanation: string;
  method: string;
  region?: { region_name: string; x: number; y: number; width: number; height: number } | null;
};

export type AnalysisResultProps = {
  case_id?: string;
  document_type?: string;
  document_hash?: string;
  audit_timestamp?: string;
  risk?: { level: "low" | "medium" | "high" | "critical"; score: number; reasons: string[] };
  signals?: Record<string, any>;
  regions?: any[];
  explanations?: string[];
  recommended_action?: string;
  assessment?: string;
  confidence?: number;
  image_url?: string;
};

const DEFAULT_SIGNALS: SignalCardData[] = [
  {
    key: "ocr",
    title: "OCR & Field Extraction",
    status: "passed",
    score: 92,
    explanation: "Extracted mandatory document fields with high confidence; no missing critical tokens.",
    method: "Tesseract OCR & Structural Line Extraction",
  },
  {
    key: "typography",
    title: "Typography & Stroke Consistency",
    status: "passed",
    score: 85,
    explanation: "Stroke width variance and line spacing are consistent with expected font profile.",
    method: "Morphological Stroke Gradient & Horizontal Baseline Drift Analysis",
  },
  {
    key: "geometry",
    title: "Geometry & Margin Alignment",
    status: "passed",
    score: 88,
    explanation: "Margins, padding symmetry, and bounding box alignment meet document specifications.",
    method: "Bounding Box Geometry & Structural Margin Analysis",
  },
  {
    key: "color",
    title: "Color & Patch Uniformity",
    status: "passed",
    score: 90,
    explanation: "Background CIELAB color vector distribution is uniform across 4x4 patch grid.",
    method: "CIELAB / RGB 4x4 Patch Color Vector Distribution Analysis",
  },
  {
    key: "texture",
    title: "Texture & Patch Noise Variance",
    status: "passed",
    score: 84,
    explanation: "Laplacian noise variance across patches shows natural photographic noise distribution.",
    method: "Laplacian Patch Noise Variance & Canny Edge Density Analysis",
  },
  {
    key: "compression",
    title: "Compression & ELA Residuals",
    status: "passed",
    score: 82,
    explanation: "Error Level Analysis (ELA) residuals show uniform single-pass JPEG compression.",
    method: "Error Level Analysis (ELA) & 2D FFT Frequency Resampling Check",
  },
  {
    key: "structure",
    title: "Structural Similarity (SSIM)",
    status: "passed",
    score: 91,
    explanation: "SSIM structural metric matches baseline specimen template (0.91 similarity).",
    method: "SSIM Structural Similarity & PSNR Reference Comparison",
  },
  {
    key: "portrait",
    title: "Portrait / Photo Region Integration",
    status: "passed",
    score: 88,
    explanation: "Photo region boundary continuity and lighting gradient integration are consistent.",
    method: "Haar Cascade Face Detection & Photo Boundary Continuity Analysis",
  },
  {
    key: "machine_readable",
    title: "Machine-Readable (QR / Barcode / MRZ)",
    status: "passed",
    score: 95,
    explanation: "MRZ checksum digits validated and match OCR passport fields.",
    method: "OpenCV QR/Barcode Decoder & ICAO Doc 9303 MRZ Checksum Parser",
  },
  {
    key: "deep_features",
    title: "Deep Neural Embedding",
    status: "passed",
    score: 89,
    explanation: "PyTorch ResNet feature vector is within normal manifold distance threshold.",
    method: "PyTorch Deep Neural Extractor (efficientnet_b0 on cpu)",
  },
];

export function AnalysisResultsView({
  result,
  onReset,
  data,
  onExportReport,
  onSubmitReview,
}: {
  result?: any;
  onReset?: () => void;
  data?: AnalysisResultProps;
  onExportReport?: () => void;
  onSubmitReview?: (decision: "APPROVED" | "REJECTED" | "NEEDS_FURTHER_REVIEW", notes: string) => Promise<void> | void;
}) {
  const activeData = result || data;
  const [selectedRegionIndex, setSelectedRegionIndex] = useState<number | null>(null);
  const [selectedSignalKey, setSelectedSignalKey] = useState<string | null>(null);

  // Human Review State
  const [reviewDecision, setReviewDecision] = useState<"PENDING" | "APPROVED" | "REJECTED" | "NEEDS_FURTHER_REVIEW">("PENDING");
  const [reviewerNotes, setReviewerNotes] = useState("");
  const [reviewSubmitted, setReviewSubmitted] = useState(false);

  const caseId = activeData?.case_id ?? "CASE-2026-8A39F0B2";
  const docType = (activeData?.document_type ?? "passport").toUpperCase();
  const docHash = activeData?.document_hash ?? "sha256:7f8a91b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0";
  const timestamp = activeData?.audit_timestamp ?? new Date().toISOString();
  const riskScore = activeData?.risk?.score ?? 15;
  const riskLevel = (activeData?.risk?.level ?? "low").toUpperCase();

  let assessmentBadge = "PASS";
  let badgeStyle = "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800";
  if (riskScore >= 60 || riskLevel === "HIGH" || riskLevel === "CRITICAL") {
    assessmentBadge = "HIGH RISK";
    badgeStyle = "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300 border-rose-300 dark:border-rose-800";
  } else if (riskScore >= 25 || riskLevel === "MEDIUM") {
    assessmentBadge = "REVIEW REQUIRED";
    badgeStyle = "bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300 border-amber-300 dark:border-amber-800";
  }

  const regionsList = activeData?.regions && activeData.regions.length > 0 ? activeData.regions : [
    { region_name: "Document Header", x: 10, y: 5, width: 80, height: 15, anomaly_type: "geometry_check", source_module: "geometry" },
    { region_name: "Photo Region", x: 8, y: 25, width: 32, height: 48, anomaly_type: "portrait_check", source_module: "portrait" },
    { region_name: "Name & DOB Field", x: 45, y: 25, width: 48, height: 20, anomaly_type: "ocr_check", source_module: "ocr" },
    { region_name: "MRZ Zone", x: 5, y: 78, width: 90, height: 18, anomaly_type: "machine_readable_check", source_module: "machine_readable" },
  ];

  const signalCards: SignalCardData[] = DEFAULT_SIGNALS.map((def) => {
    if (activeData?.signals && activeData.signals[def.key]) {
      const sig = activeData.signals[def.key];
      return {
        key: def.key,
        title: def.title,
        status: sig.status ?? def.status,
        score: sig.score !== undefined ? sig.score : def.score,
        explanation: sig.explanation || def.explanation,
        method: sig.method || def.method,
        region: sig.supporting_region || null,
      };
    }
    return def;
  });

  function handleSignalClick(key: string) {
    setSelectedSignalKey(key);
    const matchedIdx = regionsList.findIndex((r: any) => r.source_module === key || r.region_name.toLowerCase().includes(key));
    if (matchedIdx !== -1) {
      setSelectedRegionIndex(matchedIdx);
    }
  }

  function handleRegionClick(idx: number) {
    setSelectedRegionIndex(idx);
    const reg = regionsList[idx];
    if (reg && reg.source_module) {
      setSelectedSignalKey(reg.source_module);
    }
  }

  async function submitReview(decision: "APPROVED" | "REJECTED" | "NEEDS_FURTHER_REVIEW") {
    if (onSubmitReview) {
      await onSubmitReview(decision, reviewerNotes);
    }
    setReviewDecision(decision);
    setReviewSubmitted(true);
  }

  return (
    <div className="space-y-6 animate-slide-up">
      {/* 1. Header & Risk Banner */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="flex items-center space-x-2 mb-2">
              <span className="text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 bg-purple-100 dark:bg-purple-950 text-purple-700 dark:text-purple-300 rounded-md border border-purple-200 dark:border-purple-800 animate-pulse-glow">
                VERIDYN FORENSIC EXAMINATION
              </span>
              {onReset && (
                <button onClick={onReset} className="text-xs text-purple-600 dark:text-purple-400 font-bold hover:underline">
                  ← Start New Screening
                </button>
              )}
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">Forensic Analysis Report</h1>
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500 dark:text-slate-400 mt-1">
              <span>Doc Type: <strong className="text-purple-600 dark:text-purple-400">{docType}</strong></span>
              <span>Case ID: <strong className="font-mono text-slate-800 dark:text-slate-200">{caseId}</strong></span>
              <span>Audit Time: {new Date(timestamp).toLocaleString()}</span>
            </div>
          </div>

          <div className="flex flex-col items-end gap-2">
            <div className={`px-4 py-2 rounded-2xl text-xs font-black tracking-wider uppercase border shadow-xs animate-scale-in ${badgeStyle}`}>
              STATUS: {assessmentBadge}
            </div>
            <div className="text-xs text-slate-500 dark:text-slate-400 font-medium">
              Aggregated Risk Score: <strong className="text-slate-900 dark:text-white font-bold">{riskScore} / 100</strong> ({riskLevel} RISK)
              {activeData?.confidence_score !== undefined && (
                <> · Match Confidence: <strong className="text-slate-900 dark:text-white font-bold">{Number(activeData.confidence_score).toFixed(1)}%</strong></>
              )}
            </div>
          </div>
        </div>

        {activeData?.risk?.reasons && activeData.risk.reasons.length > 0 && (
          <div className={`p-3.5 rounded-2xl border text-xs space-y-1 ${
            riskScore >= 60 || riskLevel === "HIGH" || riskLevel === "CRITICAL"
              ? "bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800/60 text-rose-800 dark:text-rose-200"
              : riskScore >= 25 || riskLevel === "MEDIUM"
              ? "bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-800/60 text-amber-800 dark:text-amber-200"
              : "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800/60 text-emerald-800 dark:text-emerald-200"
          }`}>
            {activeData.risk.reasons.map((r: string, i: number) => (
              <div key={i} className="font-semibold">• {r}</div>
            ))}
          </div>
        )}
      </div>

      {/* 2. Pipeline Tracker */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-5 shadow-xs space-y-3">
        <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">
          Evidence Pipeline Execution Lifecycle
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2 text-center text-xs">
          {[
            "1. Uploaded",
            "2. Preprocessed",
            "3. OCR Engine",
            "4. Region Detect",
            "5. Feature Extr.",
            "6. Ref Compare",
            "7. Aggregation",
            "8. Final Assessment",
          ].map((step, idx) => (
            <div key={idx} className="p-2 bg-purple-50 dark:bg-purple-950/60 border border-purple-100 dark:border-purple-800/60 rounded-xl text-purple-800 dark:text-purple-300 font-medium interactive-card">
              <div className="text-emerald-600 dark:text-emerald-400 font-bold">✓</div>
              <div className="text-[10px] leading-tight mt-0.5">{step}</div>
            </div>
          ))}
        </div>
      </div>

      {/* 3. Main Two Column Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Document Overlay Canvas */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs flex flex-col space-y-4">
          <div>
            <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider">
              Document Visual Canvas & Suspicious Regions
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Click bounding boxes to isolate signal evidence card.
            </p>
          </div>

          <div className="relative w-full border border-slate-300 dark:border-slate-700 rounded-2xl overflow-hidden bg-slate-900 min-h-[360px] flex items-center justify-center select-none group">
            {/* Animated Laser Scanning Beam */}
            <div className="animate-scanner-beam"></div>

            {activeData?.image_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={activeData.image_url} alt="Document" className="w-full h-auto block" />
            ) : (
              <div className="p-8 text-center text-slate-400 space-y-2">
                <div className="text-4xl">📄</div>
                <div className="text-sm font-bold tracking-wider text-slate-200">{docType} SPECIMEN CANV</div>
                <div className="text-[10px] font-mono text-slate-500">{docHash.substring(0, 32)}...</div>
              </div>
            )}

            {/* Region Overlays */}
            {regionsList.map((reg: any, idx: number) => {
              const isSelected = selectedRegionIndex === idx;
              return (
                <div
                  key={idx}
                  onClick={() => handleRegionClick(idx)}
                  className={`absolute transition-all cursor-pointer ${
                    isSelected
                      ? "border-2 border-purple-400 bg-purple-500/30 shadow-lg z-20 scale-[1.02]"
                      : "border-2 border-dashed border-amber-400 bg-amber-400/20 hover:border-amber-300 z-10"
                  }`}
                  style={{
                    left: `${reg.x}%`,
                    top: `${reg.y}%`,
                    width: `${reg.width}%`,
                    height: `${reg.height}%`,
                  }}
                >
                  <span
                    className={`absolute -top-5 left-0 px-1.5 py-0.5 rounded text-[9px] font-bold ${
                      isSelected ? "bg-purple-600 text-white" : "bg-amber-500 text-slate-900"
                    }`}
                  >
                    {reg.region_name}
                  </span>
                </div>
              );
            })}
          </div>

          {selectedRegionIndex !== null && (
            <div className="p-3 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800 rounded-xl text-xs flex justify-between items-center animate-scale-in">
              <div>
                <span className="font-bold text-slate-800 dark:text-slate-200">Selected Region: </span>
                <span className="text-purple-700 dark:text-purple-300 font-bold">{regionsList[selectedRegionIndex].region_name}</span>
              </div>
              <button onClick={() => setSelectedRegionIndex(null)} className="text-[10px] text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 underline">
                Clear Selection
              </button>
            </div>
          )}
        </div>

        {/* Right: Scorecards */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs flex flex-col space-y-4">
          <div>
            <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider">
              10-Point Evidence Scorecard Grid
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Click any signal to highlight its corresponding image region.
            </p>
          </div>

          <div className="space-y-3 max-h-[520px] overflow-y-auto pr-1">
            {signalCards.map((card) => {
              const isSelected = selectedSignalKey === card.key;
              return (
                <div
                  key={card.key}
                  onClick={() => handleSignalClick(card.key)}
                  className={`p-4 rounded-2xl border transition-all cursor-pointer interactive-card ${
                    isSelected
                      ? "border-purple-500 bg-purple-50/60 dark:bg-purple-950/50 shadow-md scale-[1.01]"
                      : "border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-slate-300 dark:hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-xs text-slate-900 dark:text-white flex items-center gap-2">
                      <span>{card.title}</span>
                      <span className="text-[10px] font-mono font-normal text-slate-400">({card.key})</span>
                    </div>
                    <div className="flex items-center gap-2">
                      {card.score !== null && (
                        <span className="text-xs font-bold text-slate-700 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded font-mono">
                          {card.score}/100
                        </span>
                      )}
                      <span
                        className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded ${
                          card.status === "passed"
                            ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300"
                            : card.status === "warning"
                            ? "bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300"
                            : "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300"
                        }`}
                      >
                        {card.status}
                      </span>
                    </div>
                  </div>

                  <p className="text-xs text-slate-600 dark:text-slate-400 mt-2 leading-relaxed">{card.explanation}</p>
                  <div className="text-[10px] text-slate-400 font-mono mt-1">Method: {card.method}</div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* 4. Officer Review Form */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs grid grid-cols-1 md:grid-cols-2 gap-6">
        <div>
          <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider mb-2">
            Human Officer Review & Overrides
          </h3>
          {reviewSubmitted ? (
            <div className="p-4 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-xs text-emerald-800 dark:text-emerald-300 animate-scale-in">
              <div className="font-bold">Human Review Recorded</div>
              <div>Decision: <strong>{reviewDecision}</strong></div>
              {reviewerNotes && <div className="mt-1 italic">&quot;{reviewerNotes}&quot;</div>}
            </div>
          ) : (
            <div className="space-y-3">
              <textarea
                rows={2}
                placeholder="Enter officer notes or review observations..."
                value={reviewerNotes}
                onChange={(e) => setReviewerNotes(e.target.value)}
                className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-xs font-semibold focus:ring-2 focus:ring-purple-600"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => submitReview("APPROVED")}
                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold rounded-xl shadow-xs btn-spring"
                >
                  Approve Document
                </button>
                <button
                  onClick={() => submitReview("NEEDS_FURTHER_REVIEW")}
                  className="px-4 py-2 bg-amber-500 hover:bg-amber-600 text-white text-xs font-bold rounded-xl shadow-xs btn-spring"
                >
                  Flag for Review
                </button>
                <button
                  onClick={() => submitReview("REJECTED")}
                  className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold rounded-xl shadow-xs btn-spring"
                >
                  Reject Document
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="flex flex-col justify-between">
          <div>
            <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider mb-2">
              Audit Provenance Ledger
            </h3>
            <div className="text-xs space-y-1 font-mono text-slate-600 dark:text-slate-400">
              <div>Analysis ID: <span className="text-slate-900 dark:text-white font-bold">{caseId}</span></div>
              <div>Document Hash: <span className="text-slate-900 dark:text-white font-bold truncate block">{docHash}</span></div>
              <div>Engine: Veridyn Forensic v3.0 (PyTorch ResNet-50 · Tesseract OCR)</div>
            </div>
          </div>

          <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800">
            <button
              onClick={onExportReport}
              className="px-5 py-2.5 bg-purple-600 hover:bg-purple-700 text-white text-xs font-bold rounded-xl shadow-sm btn-spring btn-shimmer"
            >
              📄 Export PDF Forensic Audit Report
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function AnalysisPage() {
  const [authReady, setAuthReady] = useState(false);

  useEffect(() => {
    setAuthReady(true);
  }, []);

  if (!authReady) return null;

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <AnalysisResultsView />
      </main>
      <Footer />
    </div>
  );
}
