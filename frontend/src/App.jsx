import React, { useEffect, useState, useCallback } from "react";
import {
  LayoutDashboard,
  FileWarning,
  Microscope,
  ShieldCheck,
  Bot,
  FileDown,
  Download,
} from "lucide-react";
import { api } from "./api";
import OverviewTab from "./components/OverviewTab";
import FindingsTab from "./components/FindingsTab";
import ForensicsTab from "./components/ForensicsTab";
import VendorsControlsTab from "./components/VendorsControlsTab";
import CopilotTab from "./components/CopilotTab";

const TABS = [
  { id: "overview", label: "Executive Overview", icon: LayoutDashboard },
  { id: "findings", label: "5-Cs Audit Findings", icon: FileWarning },
  { id: "forensics", label: "Forensics & ML Lab", icon: Microscope },
  { id: "controls", label: "Controls & Vendors", icon: ShieldCheck },
  { id: "copilot", label: "AI Audit Copilot & SQL", icon: Bot },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [findings, setFindings] = useState([]);
  const [severityFilter, setSeverityFilter] = useState("All");
  const [forensics, setForensics] = useState(null);
  const [controls, setControls] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(async (sev = severityFilter) => {
    setLoading(true);
    setError("");
    try {
      const [ov, fd, fo, ct] = await Promise.all([
        api.getOverview(),
        api.getFindings(sev),
        api.getForensics(80),
        api.getControls(60),
      ]);
      setOverview(ov);
      setFindings(fd.findings);
      setForensics(fo);
      setControls(ct);
    } catch (err) {
      setError(err.message || "Failed to load audit engine data.");
    } finally {
      setLoading(false);
    }
  }, [severityFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSeverityChange = async (sev) => {
    setSeverityFilter(sev);
    try {
      const fd = await api.getFindings(sev);
      setFindings(fd.findings);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Executive Bar */}
      <header className="sticky top-0 z-20 border-b border-slate-800 bg-slate-950 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/20 border border-sky-400/30 font-mono text-sm font-bold text-sky-300">
              AP
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight">AuditPulse AI</h1>
              <p className="text-[11px] text-slate-400">
                Finance, Internal Audit &amp; Advisory Forensics Platform
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <a
              href="/api/reports/export-anomalies-csv"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" /> Flagged CSV
            </a>
            <a
              href="/api/reports/export-pdf"
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-sky-500"
            >
              <FileDown className="h-3.5 w-3.5" /> Audit Committee PDF
            </a>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="mx-auto max-w-7xl px-4 sm:px-6 flex gap-1 overflow-x-auto border-t border-slate-800/80">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`inline-flex items-center gap-2 border-b-2 px-3.5 py-2.5 text-xs font-medium whitespace-nowrap transition ${
                  active
                    ? "border-sky-400 text-sky-300"
                    : "border-transparent text-slate-400 hover:text-slate-200"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Workspace */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {error && (
          <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            {error}
          </div>
        )}

        {loading && !overview ? (
          <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
            Running forensic analytics, Benford&apos;s Law tests, and Isolation Forest scoring...
          </div>
        ) : (
          <>
            {activeTab === "overview" && (
              <OverviewTab data={overview} onNavigate={setActiveTab} />
            )}
            {activeTab === "findings" && (
              <FindingsTab
                findings={findings}
                severityFilter={severityFilter}
                onSeverityChange={handleSeverityChange}
              />
            )}
            {activeTab === "forensics" && <ForensicsTab forensics={forensics} />}
            {activeTab === "controls" && (
              <VendorsControlsTab
                controls={controls}
                onDatasetChanged={() => loadAll(severityFilter)}
              />
            )}
            {activeTab === "copilot" && <CopilotTab />}
          </>
        )}
      </main>
    </div>
  );
}
