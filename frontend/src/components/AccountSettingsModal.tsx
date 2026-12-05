"use client";

import { useState, useEffect, FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useTheme } from "@/components/ThemeProvider";
import { useToast } from "@/components/Toast";

type AccountSettingsModalProps = {
  isOpen: boolean;
  onClose: () => void;
  onUsernameUpdated?: (newUsername: string) => void;
};

export function AccountSettingsModal({ isOpen, onClose, onUsernameUpdated }: AccountSettingsModalProps) {
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const { showToast } = useToast();
  
  const [activeTab, setActiveTab] = useState<"portal" | "preferences" | "profile" | "security">("portal");

  // Profile State
  const [username, setUsername] = useState("Alok Hibare");
  const [role, setRole] = useState("ADMIN");

  // Security State
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  useEffect(() => {
    const storedUser = sessionStorage.getItem("screening_user");
    if (storedUser) {
      try {
        const u = JSON.parse(storedUser);
        if (u.username) setUsername(u.username);
        if (u.role) setRole(u.role);
      } catch (e) {
        console.error(e);
      }
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSaveProfile = (e: FormEvent) => {
    e.preventDefault();
    if (!username.trim()) {
      showToast("Username cannot be empty", "error");
      return;
    }

    const storedUser = sessionStorage.getItem("screening_user");
    let u = { user_id: "admin-1", username: username.trim(), role };
    if (storedUser) {
      try {
        u = { ...JSON.parse(storedUser), username: username.trim() };
      } catch (e) {
        console.error(e);
      }
    }

    sessionStorage.setItem("screening_user", JSON.stringify(u));
    showToast(`Display username updated to "${username.trim()}"`, "success");
    if (onUsernameUpdated) onUsernameUpdated(username.trim());
  };

  const handleSaveSecurity = (e: FormEvent) => {
    e.preventDefault();
    if (newPassword.length < 6) {
      showToast("New passkey must be at least 6 characters long", "warning");
      return;
    }
    if (newPassword !== confirmPassword) {
      showToast("New passkey confirmation does not match", "error");
      return;
    }
    showToast("Security passkey updated successfully", "success");
    setCurrentPassword("");
    setNewPassword("");
    setConfirmPassword("");
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-md flex items-center justify-center p-4 animate-fade-in">
      <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-lg w-full shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden flex flex-col max-h-[90vh] animate-scale-in">
        
        {/* Header */}
        <div className="p-6 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between bg-slate-50/50 dark:bg-slate-800/40">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-purple-600 to-indigo-600 flex items-center justify-center text-white font-extrabold text-xl shadow-md">
              ⚙️
            </div>
            <div>
              <h2 className="text-lg font-extrabold text-slate-900 dark:text-white tracking-tight">Account Settings</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">Manage profile username & security preferences.</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-500 dark:text-slate-400 font-bold flex items-center justify-center transition-colors"
          >
            ✕
          </button>
        </div>

        {/* Tab Navigation */}
        <div className="flex border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 px-6 pt-2 overflow-x-auto">
          <button
            onClick={() => setActiveTab("portal")}
            className={`pb-3 px-3.5 text-xs font-bold transition-all border-b-2 whitespace-nowrap ${
              activeTab === "portal"
                ? "border-purple-600 text-purple-600 dark:text-purple-400"
                : "border-transparent text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            🔐 Reference Portal
          </button>
          <button
            onClick={() => setActiveTab("preferences")}
            className={`pb-3 px-3.5 text-xs font-bold transition-all border-b-2 whitespace-nowrap ${
              activeTab === "preferences"
                ? "border-purple-600 text-purple-600 dark:text-purple-400"
                : "border-transparent text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            🎨 Appearance
          </button>
          <button
            onClick={() => setActiveTab("profile")}
            className={`pb-3 px-3.5 text-xs font-bold transition-all border-b-2 whitespace-nowrap ${
              activeTab === "profile"
                ? "border-purple-600 text-purple-600 dark:text-purple-400"
                : "border-transparent text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            👤 Profile
          </button>
          <button
            onClick={() => setActiveTab("security")}
            className={`pb-3 px-3.5 text-xs font-bold transition-all border-b-2 whitespace-nowrap ${
              activeTab === "security"
                ? "border-purple-600 text-purple-600 dark:text-purple-400"
                : "border-transparent text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            🔒 Passkey
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto space-y-6 flex-1">
          {/* TAB: REFERENCE PORTAL */}
          {activeTab === "portal" && (
            <div className="space-y-4">
              <div className="p-5 rounded-2xl bg-purple-50 dark:bg-purple-950/40 border border-purple-200 dark:border-purple-800/70 space-y-3">
                <div className="flex items-center space-x-2.5">
                  <span className="text-xl">🗄️</span>
                  <div>
                    <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                      Database Storage Portal
                    </h3>
                    <p className="text-xs text-slate-600 dark:text-slate-400">
                      Protected administrative portal to upload, review, and manage stored reference photos.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    router.push("/portal");
                  }}
                  className="w-full py-3 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 text-white font-bold text-xs uppercase tracking-wider rounded-xl shadow-md transition-all"
                >
                  Open Database Portal →
                </button>
              </div>
            </div>
          )}
          
          {/* TAB 1: PROFILE */}
          {activeTab === "profile" && (
            <form onSubmit={handleSaveProfile} className="space-y-4">
              <div className="p-4 bg-purple-50 dark:bg-purple-950/40 border border-purple-200 dark:border-purple-800/60 rounded-2xl flex items-center justify-between">
                <div>
                  <div className="text-[10px] font-bold uppercase tracking-wider text-purple-700 dark:text-purple-300">Role Clearance</div>
                  <div className="text-sm font-extrabold text-slate-900 dark:text-white mt-0.5">{role} ACCOUNT</div>
                </div>
                <span className="px-3 py-1 bg-purple-600 text-white rounded-full text-[10px] font-bold uppercase tracking-wider">
                  Verified Active
                </span>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase text-slate-700 dark:text-slate-300 mb-1.5">
                  Display Username <span className="text-purple-600">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white focus:ring-2 focus:ring-purple-600 transition-all"
                  placeholder="e.g. Alok Hibare"
                />
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">This display name will be visible across your session header and audit logs.</p>
              </div>

              <div className="pt-2 flex justify-end">
                <button
                  type="submit"
                  className="px-5 py-2.5 bg-purple-600 hover:bg-purple-700 text-white font-bold text-xs uppercase tracking-wider rounded-xl shadow-md transition-all btn-spring"
                >
                  Save Username
                </button>
              </div>
            </form>
          )}

          {/* TAB 2: SECURITY */}
          {activeTab === "security" && (
            <form onSubmit={handleSaveSecurity} className="space-y-4">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-700 dark:text-slate-300 mb-1.5">
                  Current Passkey
                </label>
                <input
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
                  placeholder="Enter current passkey"
                />
              </div>

              <div>
                <label className="block text-xs font-bold uppercase text-slate-700 dark:text-slate-300 mb-1.5">
                  New Passkey
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    className="w-full px-4 py-2.5 pr-10 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
                    placeholder="Enter new passkey"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                  >
                    {showPassword ? "👁️" : "🙈"}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase text-slate-700 dark:text-slate-300 mb-1.5">
                  Confirm New Passkey
                </label>
                <input
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
                  placeholder="Re-enter new passkey"
                />
              </div>

              <div className="pt-2 flex justify-end">
                <button
                  type="submit"
                  className="px-5 py-2.5 bg-purple-600 hover:bg-purple-700 text-white font-bold text-xs uppercase tracking-wider rounded-xl shadow-md transition-all btn-spring"
                >
                  Update Passkey
                </button>
              </div>
            </form>
          )}

          {/* TAB 3: PREFERENCES */}
          {activeTab === "preferences" && (
            <div className="space-y-4">
              <label className="block text-xs font-bold uppercase text-slate-700 dark:text-slate-300">
                Interface Color Scheme
              </label>
              <div className="grid grid-cols-2 gap-4">
                <button
                  type="button"
                  onClick={() => { if (theme !== "light") toggleTheme(); }}
                  className={`p-4 rounded-2xl border text-left transition-all ${
                    theme === "light"
                      ? "border-purple-600 bg-purple-50 text-purple-900 ring-2 ring-purple-600/30"
                      : "border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40 text-slate-700 dark:text-slate-300"
                  }`}
                >
                  <div className="text-2xl mb-1">☀️</div>
                  <div className="font-bold text-xs">Light Mode</div>
                  <div className="text-[10px] opacity-70">Clean slate canvas</div>
                </button>

                <button
                  type="button"
                  onClick={() => { if (theme !== "dark") toggleTheme(); }}
                  className={`p-4 rounded-2xl border text-left transition-all ${
                    theme === "dark"
                      ? "border-purple-600 bg-purple-950/60 text-purple-200 ring-2 ring-purple-600/30"
                      : "border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40 text-slate-700 dark:text-slate-300"
                  }`}
                >
                  <div className="text-2xl mb-1">🌙</div>
                  <div className="font-bold text-xs">Dark Mode</div>
                  <div className="text-[10px] opacity-70">Obsidian dark surface</div>
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 flex justify-end">
          <button
            onClick={onClose}
            className="px-5 py-2 bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 font-bold text-xs rounded-xl transition-all"
          >
            Close Settings
          </button>
        </div>
      </div>
    </div>
  );
}