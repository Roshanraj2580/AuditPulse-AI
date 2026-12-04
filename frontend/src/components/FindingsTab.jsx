import React, { useState } from "react";
import { ChevronDown, ChevronUp, FileCheck2 } from "lucide-react";
import { formatINR } from "../api";

const SEV_CLASSES = {
  Critical: "bg-rose-100 text-rose-800 border border-rose-200",
  High: "bg-amber-100 text-amber-800 border border-amber-200",
  Medium: "bg-indigo-100 text-indigo-800 border border-indigo-200",
};

export default function FindingsTab({ findings, severityFilter, onSeverityChange }) {
  const [expanded, setExpanded] = useState("AUD-01");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2.5">
          <FileCheck2 className="h-5 w-5 text-slate-700" />
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Internal Audit Working Papers (5-Cs Advisory Framework)
            </h2>
            <p className="text-xs text-slate-500">
              Structured Condition, Criteria, Cause, Effect &amp; Management Recommendation
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {["All", "Critical", "High", "Medium"].map((sev) => (
            <button
              key={sev}
              onClick={() => onSeverityChange(sev)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                severityFilter === sev
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-4">
        {findings.map((f) => {
          const isOpen = expanded === f.finding_id;
          return (
            <div
              key={f.finding_id}
              className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"
            >
              <button
                onClick={() => setExpanded(isOpen ? null : f.finding_id)}
                className="flex w-full items-center justify-between gap-4 p-5 text-left hover:bg-slate-50"
              >
                <div className="flex flex-wrap items-center gap-3">
                  <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs font-semibold text-white">
                    {f.finding_id}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      SEV_CLASSES[f.severity] || "bg-slate-100"
                    }`}
                  >
                    {f.severity}
                  </span>
                  <h3 className="text-base font-semibold text-slate-900">{f.title}</h3>
                  <span className="text-xs text-slate-500">• {f.category}</span>
                </div>
                <div className="flex items-center gap-5 shrink-0">
                  <div className="text-right">
                    <p className="text-xs text-slate-500">{f.affected_count} exceptions</p>
                    <p className="text-sm font-bold text-slate-900">
                      {formatINR(f.financial_exposure)}
                    </p>
                  </div>
                  {isOpen ? (
                    <ChevronUp className="h-5 w-5 text-slate-400" />
                  ) : (
                    <ChevronDown className="h-5 w-5 text-slate-400" />
                  )}
                </div>
              </button>

              {isOpen && (
                <div className="border-t border-slate-200 bg-slate-50/70 p-5 space-y-4">
                  <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                    <div className="rounded-lg border border-slate-200 bg-white p-3.5">
                      <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                        1. Condition
                      </p>
                      <p className="mt-1 text-sm text-slate-800">{f.condition}</p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-white p-3.5">
                      <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                        2. Criteria (Policy Standard)
                      </p>
                      <p className="mt-1 text-sm text-slate-800">{f.criteria}</p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-white p-3.5">
                      <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                        3. Root Cause
                      </p>
                      <p className="mt-1 text-sm text-slate-800">{f.cause}</p>
                    </div>
                    <div className="rounded-lg border border-rose-200 bg-rose-50/50 p-3.5">
                      <p className="text-xs font-bold uppercase tracking-wider text-rose-700">
                        4. Business Effect &amp; Exposure
                      </p>
                      <p className="mt-1 text-sm text-slate-900">{f.effect}</p>
                    </div>
                  </div>

                  <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-4">
                    <p className="text-xs font-bold uppercase tracking-wider text-emerald-800">
                      5. Management Recommendation
                    </p>
                    <p className="mt-1 text-sm font-medium text-emerald-950">
                      {f.recommendation}
                    </p>
                  </div>

                  {f.samples && f.samples.length > 0 && (
                    <div className="rounded-lg border border-slate-200 bg-white p-4">
                      <p className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                        Sample Audit Evidence ({f.samples.length} records)
                      </p>
                      <div className="max-h-56 overflow-auto">
                        <pre className="text-xs text-slate-700 whitespace-pre-wrap font-mono">
                          {JSON.stringify(f.samples.slice(0, 4), null, 2)}
                        </pre>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
