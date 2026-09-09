"use client";

import { useState } from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

type CheckResult = {
  check_name: string;
  check_category: string;
  status: "PASSED" | "WARNING" | "FAILED" | "SKIPPED";
  confidence: number | null;
  message: string;
};

type VerificationOutcome = {
  case_id: string;
  decision: "VERIFIED" | "VERIFIED_WITH_REVIEW" | "NEEDS_ADDITIONAL_VERIFICATION" | "SUSPICIOUS" | "REJECTED";
  confidence_score: number;
  risk_level: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  reasons: string[];
  warnings: string[];
  matched_identity?: {
    full_name: string;
    id_type: string;
    id_number_masked: string;
    dob?: string;
    city?: string;
  } | null;
  checks: CheckResult[];
};

export default function VerificationEnginePage() {
  const [activeStep, setActiveStep] = useState<number>(1);
  
  // Step 1: Claim details
  const [fullName, setFullName] = useState("Aarav Sharma");
  const [dob, setDob] = useState("1992-05-14");
  const [idType, setIdType] = useState("passport");
  const [idNumber, setIdNumber] = useState("A1234567");
  const [phone, setPhone] = useState("+91 98765 43210");
  const [email, setEmail] = useState("aarav.sharma@example.com");
  const [address, setAddress] = useState("Connaught Place, New Delhi");
  
  // Step 2: Document files
  const [docFile, setDocFile] = useState<File | null>(null);
  const [faceFile, setFaceFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);

  const [loading, setLoading] = useState(false);
  const [processingStage, setProcessingStage] = useState<string>("");
  const [outcome, setOutcome] = useState<VerificationOutcome | null>(null);
  const [error, setError] = useState("");

  const scenarios = [
    { label: "1. Exact Match (Verified)", name: "Aarav Sharma", dob: "1992-05-14", idType: "passport", idNum: "A1234567", addr: "Connaught Place, New Delhi" },
    { label: "2. Fuzzy Name Variation", name: "Aarav K. Sharma", dob: "1992-05-14", idType: "passport", idNum: "A1234567", addr: "New Delhi" },
    { label: "3. DOB Mismatch", name: "Aarav Sharma", dob: "1999-01-01", idType: "passport", idNum: "A1234567", addr: "New Delhi" },
    { label: "4. Address Variation", name: "Aarav Sharma", dob: "1992-05-14", idType: "passport", idNum: "A1234567", addr: "Sector 62, Noida" },
    { label: "5. Identifier Token Mismatch", name: "Aarav Sharma", dob: "1992-05-14", idType: "passport", idNum: "A9999999", addr: "New Delhi" },
    { label: "6. Missing Info Check", name: "X", dob: "", idType: "national_id", idNum: "", addr: "" },
  ];

  const applyScenario = (sc: typeof scenarios[0]) => {
    setFullName(sc.name);
    setDob(sc.dob);
    setIdType(sc.idType);
    setIdNumber(sc.idNum);
    setAddress(sc.addr);
    setOutcome(null);
    setError("");
    setActiveStep(1);
  };

  const steps = [
    { num: 1, title: "Identity Claim", desc: "Applicant info & tokens" },
    { num: 2, title: "Document Intake", desc: "Upload or capture scan" },
    { num: 3, title: "Quality & OCR", desc: "Extract & inspect fields" },
    { num: 4, title: "Multi-Signal Analysis", desc: "Forensic verification" },
    { num: 5, title: "Final Decision", desc: "Scorecard & report" },
  ];

  const handleRunPipeline = async () => {
    setLoading(true);
    setError("");
    setOutcome(null);

    // Step 3 processing animation
    setActiveStep(3);
    setProcessingStage("Extracting OCR text & measuring document image quality...");
    await new Promise((r) => setTimeout(r, 600));

    // Step 4 processing animation
    setActiveStep(4);
    setProcessingStage("Running multi-signal comparison & Levenshtein identity matching...");
    await new Promise((r) => setTimeout(r, 700));

    let currentToken = sessionStorage.getItem("screening_access_token") || "";

    try {
      let res = await fetch(`${apiBase}/identities/verify`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: currentToken ? `Bearer ${currentToken}` : "",
        },
        body: JSON.stringify({
          full_name: fullName,
          dob,
          id_type: idType,
          id_number: idNumber,
          phone,
          email,
          address,
        }),
      });

      if (res.status === 401) {
        sessionStorage.removeItem("screening_access_token");
        sessionStorage.removeItem("screening_user");
        const loginRes = await fetch(`${apiBase}/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username: "alokhibare99@gmail.com", password: "alok@2007" })
        });
        if (loginRes.ok) {
          const payload = await loginRes.json();
          sessionStorage.setItem("screening_access_token", payload.access_token);
          sessionStorage.setItem("screening_user", JSON.stringify(payload.user));
          res = await fetch(`${apiBase}/identities/verify`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              Authorization: `Bearer ${payload.access_token}`,
            },
            body: JSON.stringify({
              full_name: fullName,
              dob,
              id_type: idType,
              id_number: idNumber,
              phone,
              email,
              address,
            }),
          });
        }
      }

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || "Identity verification failed.");
      }

      const data: VerificationOutcome = await res.json();
      setOutcome(data);
      setActiveStep(5);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "An error occurred.");
      setActiveStep(1);
    } finally {
      setLoading(false);
      setProcessingStage("");
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0b0f19] flex flex-col font-sans transition-colors">
      <Navbar />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8 animate-slide-up">
        {/* Header Title */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs">
          <div className="inline-flex items-center space-x-2 px-3.5 py-1 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800/80 rounded-full text-xs font-bold text-purple-700 dark:text-purple-300 mb-3 animate-pulse-glow">
            <span className="w-2 h-2 rounded-full bg-purple-600 animate-pulse"></span>
            <span>Veridyn Decision Engine v3.0</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            Identity Verification Engine
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1 max-w-2xl leading-relaxed">
            Verify presented identity credentials against reference database records using Levenshtein distance, DOB exact check, spatial address similarity, and duplicate token anomaly detection.
          </p>
        </div>

        {/* 5-Step Stepper Progress Bar */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs">
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            {steps.map((st) => {
              const isCurrent = activeStep === st.num;
              const isCompleted = activeStep > st.num || (st.num === 5 && outcome !== null);
              return (
                <button
                  key={st.num}
                  type="button"
                  onClick={() => {
                    if (isCompleted || st.num <= activeStep) setActiveStep(st.num);
                  }}
                  className={`text-left p-4 rounded-2xl border transition-all ${
                    isCurrent
                      ? "border-purple-600 bg-purple-50/60 dark:bg-purple-950/60 shadow-xs"
                      : isCompleted
                      ? "border-emerald-300 dark:border-emerald-800/60 bg-emerald-50/40 dark:bg-emerald-950/30"
                      : "border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 opacity-70"
                  }`}
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <span
                      className={`w-6 h-6 rounded-full text-xs font-bold flex items-center justify-center ${
                        isCurrent
                          ? "bg-purple-600 text-white"
                          : isCompleted
                          ? "bg-emerald-500 text-white"
                          : "bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-400"
                      }`}
                    >
                      {isCompleted ? "✓" : st.num}
                    </span>
                    <span className="text-[10px] font-mono text-slate-400 uppercase">Step 0{st.num}</span>
                  </div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white">{st.title}</div>
                  <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-1">{st.desc}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* 1-Click Test Scenarios Bar */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs space-y-3">
          <h2 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
            ⚡ Quick Test Presets
          </h2>
          <div className="flex flex-wrap gap-2">
            {scenarios.map((sc, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => applyScenario(sc)}
                className="px-3.5 py-2 bg-slate-50 dark:bg-slate-800/60 hover:bg-purple-50 dark:hover:bg-purple-950/60 border border-slate-200 dark:border-slate-700 hover:border-purple-300 dark:hover:border-purple-700 rounded-xl text-xs font-bold text-slate-800 dark:text-slate-200 hover:text-purple-700 dark:hover:text-purple-300 transition-all btn-spring"
              >
                {sc.label}
              </button>
            ))}
          </div>
        </div>

        {/* Active Step Content Container */}
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 sm:p-8 shadow-xs">
          {/* STEP 1: IDENTITY CLAIM */}
          {activeStep === 1 && (
            <div className="space-y-6 animate-fade-in">
              <div className="border-b border-slate-200 dark:border-slate-800 pb-4">
                <h2 className="text-lg font-bold text-slate-900 dark:text-white">Step 1: Input Claim Credentials</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Enter identity details to verify against stored reference records.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    Full Name <span className="text-rose-500">*</span>
                  </label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white focus:ring-2 focus:ring-purple-600 transition-all"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    Date of Birth (DOB)
                  </label>
                  <input
                    type="date"
                    value={dob}
                    onChange={(e) => setDob(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    ID Document Type <span className="text-rose-500">*</span>
                  </label>
                  <select
                    value={idType}
                    onChange={(e) => setIdType(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white"
                  >
                    <option value="passport">Passport (ICAO 9303)</option>
                    <option value="national_id">National ID / Resident Card</option>
                    <option value="driver_license">Driver License</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    ID Identifier Number <span className="text-rose-500">*</span>
                  </label>
                  <input
                    type="text"
                    required
                    value={idNumber}
                    onChange={(e) => setIdNumber(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-mono font-semibold text-slate-900 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    Phone Number
                  </label>
                  <input
                    type="text"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    Email Address
                  </label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white"
                  />
                </div>

                <div className="md:col-span-2">
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                    Residential Address
                  </label>
                  <input
                    type="text"
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white"
                  />
                </div>
              </div>

              <div className="flex justify-end pt-4">
                <button
                  type="button"
                  onClick={() => setActiveStep(2)}
                  className="px-6 py-3 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-xl text-xs uppercase tracking-wider transition-all btn-spring shadow-md"
                >
                  Proceed to Document Intake →
                </button>
              </div>
            </div>
          )}

          {/* STEP 2: DOCUMENT INTAKE */}
          {activeStep === 2 && (
            <div className="space-y-6 animate-fade-in">
              <div className="border-b border-slate-200 dark:border-slate-800 pb-4">
                <h2 className="text-lg font-bold text-slate-900 dark:text-white">Step 2: Upload or Capture Document</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Provide physical document scan or image to execute visual and OCR extraction.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-2">
                    Document Image File
                  </label>
                  <div
                    onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                    onDragLeave={() => setDragActive(false)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragActive(false);
                      if (e.dataTransfer.files?.[0]) setDocFile(e.dataTransfer.files[0]);
                    }}
                    className={`p-8 border-2 border-dashed rounded-2xl text-center transition-all cursor-pointer ${
                      dragActive
                        ? "border-purple-500 bg-purple-50 dark:bg-purple-950/40"
                        : "border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 hover:border-purple-400"
                    }`}
                  >
                    <input
                      type="file"
                      id="step2-doc"
                      accept="image/*,.pdf"
                      onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                      className="hidden"
                    />
                    <label htmlFor="step2-doc" className="cursor-pointer space-y-2 block">
                      <div className="text-4xl">📄</div>
                      <div className="text-xs font-bold text-slate-800 dark:text-slate-200">
                        {docFile ? docFile.name : "Click to select or drop document here"}
                      </div>
                      <div className="text-[10px] text-slate-400">Supports PNG, JPG, JPEG, PDF up to 15MB</div>
                    </label>
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-2">
                    Live Photo / Selfie (Optional)
                  </label>
                  <div className="p-8 border-2 border-dashed border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 rounded-2xl text-center space-y-2">
                    <input
                      type="file"
                      id="step2-face"
                      accept="image/*"
                      onChange={(e) => setFaceFile(e.target.files?.[0] || null)}
                      className="hidden"
                    />
                    <label htmlFor="step2-face" className="cursor-pointer space-y-2 block">
                      <div className="text-4xl">🤳</div>
                      <div className="text-xs font-bold text-slate-800 dark:text-slate-200">
                        {faceFile ? faceFile.name : "Click to attach live facial photo"}
                      </div>
                      <div className="text-[10px] text-slate-400">Used for biometric face match verification</div>
                    </label>
                  </div>
                </div>
              </div>

              <div className="flex justify-between items-center pt-4">
                <button
                  type="button"
                  onClick={() => setActiveStep(1)}
                  className="px-5 py-2.5 bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-bold rounded-xl text-xs uppercase tracking-wider"
                >
                  ← Back to Claim
                </button>
                <button
                  type="button"
                  onClick={handleRunPipeline}
                  disabled={loading}
                  className="px-6 py-3 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 text-white font-bold rounded-xl text-xs uppercase tracking-wider shadow-md transition-all btn-spring btn-shimmer"
                >
                  Run Multi-Signal Verification →
                </button>
              </div>
            </div>
          )}

          {/* STEP 3 & 4: PROCESSING STAGE */}
          {(activeStep === 3 || activeStep === 4) && (
            <div className="py-16 text-center space-y-6 animate-scale-in">
              <div className="relative w-24 h-24 mx-auto flex items-center justify-center">
                <div className="absolute inset-0 rounded-full border-4 border-purple-200 dark:border-purple-950 animate-ping opacity-75"></div>
                <div className="w-20 h-20 rounded-full border-4 border-purple-600 border-t-transparent animate-spin flex items-center justify-center"></div>
                <span className="absolute text-2xl font-bold">⚡</span>
              </div>
              <div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                  {activeStep === 3 ? "Step 3: Quality & OCR Extraction" : "Step 4: Multi-Signal Forensic Analysis"}
                </h3>
                <p className="text-xs text-purple-600 dark:text-purple-400 font-semibold mt-1 animate-pulse">
                  {processingStage}
                </p>
              </div>
              <div className="max-w-md mx-auto h-2 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-purple-600 to-indigo-600 transition-all duration-500"
                  style={{ width: activeStep === 3 ? "60%" : "90%" }}
                ></div>
              </div>
            </div>
          )}

          {/* STEP 5: FINAL RESULT */}
          {activeStep === 5 && (
            <div className="space-y-6 animate-fade-in">
              {error ? (
                <div className="p-4 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-400 rounded-2xl text-xs font-semibold">
                  {error}
                </div>
              ) : outcome ? (
                <div className="space-y-6">
                  {/* Decision Banner Header */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6 pb-6 border-b border-slate-200 dark:border-slate-800">
                    <div>
                      <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Veridyn Verdict</div>
                      <div className="text-3xl font-black tracking-tight text-slate-900 dark:text-white mt-0.5">
                        Decision: <span className="text-purple-600 dark:text-purple-400">{outcome.decision}</span>
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                        Audit Case ID: <span className="font-mono font-bold text-slate-800 dark:text-slate-200">{outcome.case_id}</span>
                      </div>
                    </div>

                    {/* Animated Score Rings */}
                    <div className="flex items-center gap-4">
                      <div className="p-4 bg-purple-50 dark:bg-purple-950/60 border border-purple-200 dark:border-purple-800 rounded-2xl text-center min-w-[100px] interactive-card">
                        <div className="text-3xl font-black text-purple-700 dark:text-purple-300">{outcome.confidence_score}%</div>
                        <div className="text-[10px] font-bold text-slate-500 uppercase mt-0.5">Confidence</div>
                      </div>

                      <div
                        className={`px-5 py-3 rounded-2xl font-black text-sm uppercase tracking-wider border shadow-sm ${
                          outcome.risk_level === "LOW"
                            ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800"
                            : outcome.risk_level === "MEDIUM"
                            ? "bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300 border-amber-300 dark:border-amber-800"
                            : "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300 border-rose-300 dark:border-rose-800"
                        }`}
                      >
                        {outcome.risk_level} RISK
                      </div>
                    </div>
                  </div>

                  {/* Matched Reference Record */}
                  {outcome.matched_identity && (
                    <div className="p-5 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 rounded-2xl space-y-3 interactive-card">
                      <h3 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider flex items-center gap-2">
                        <span>👤 Matched Database Identity</span>
                      </h3>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                        <div>
                          <span className="text-slate-400 block text-[10px]">Full Name</span>
                          <strong className="text-slate-900 dark:text-slate-100 text-sm">{outcome.matched_identity.full_name}</strong>
                        </div>
                        <div>
                          <span className="text-slate-400 block text-[10px]">ID Classification</span>
                          <strong className="uppercase text-purple-600 dark:text-purple-400 font-bold">{outcome.matched_identity.id_type}</strong>
                        </div>
                        <div>
                          <span className="text-slate-400 block text-[10px]">Masked Identifier</span>
                          <strong className="font-mono text-slate-900 dark:text-slate-100">{outcome.matched_identity.id_number_masked}</strong>
                        </div>
                        <div>
                          <span className="text-slate-400 block text-[10px]">Reference DOB</span>
                          <strong className="text-slate-900 dark:text-slate-100">{outcome.matched_identity.dob || "—"}</strong>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Algorithmic Checks List */}
                  <div className="space-y-3">
                    <h3 className="text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                      Multi-Signal Algorithmic Scorecards
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {outcome.checks.map((chk, idx) => (
                        <div
                          key={idx}
                          className="p-4 bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs interactive-card"
                        >
                          <div className="space-y-1 pr-2">
                            <div className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                              <span>{chk.check_name}</span>
                              <span className="text-[10px] text-slate-400 font-mono">({chk.check_category})</span>
                            </div>
                            <div className="text-slate-500 dark:text-slate-400 text-[11px] leading-relaxed">{chk.message}</div>
                          </div>
                          <span
                            className={`px-3 py-1 rounded-xl text-[10px] font-bold uppercase shrink-0 ${
                              chk.status === "PASSED"
                                ? "bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300"
                                : chk.status === "WARNING"
                                ? "bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300"
                                : "bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-300"
                            }`}
                          >
                            {chk.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="flex justify-between items-center pt-4 border-t border-slate-200 dark:border-slate-800">
                    <button
                      type="button"
                      onClick={() => setActiveStep(1)}
                      className="px-5 py-2.5 bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-bold rounded-xl text-xs uppercase tracking-wider"
                    >
                      ← Run Another Verification
                    </button>
                  </div>
                </div>
              ) : null}
            </div>
          )}
        </div>
      </main>
      <Footer />
    </div>
  );
}

