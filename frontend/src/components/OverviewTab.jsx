import React from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ComposedChart,
  Line,
} from "recharts";
import { AlertTriangle, ShieldAlert, IndianRupee, Activity, ArrowRight } from "lucide-react";
import { formatINR } from "../api";

const SEVERITY_BADGE = {
  Critical: "bg-rose-100 text-rose-800 border border-rose-200",
  High: "bg-amber-100 text-amber-800 border border-amber-200",
  Medium: "bg-indigo-100 text-indigo-800 border border-indigo-200",
};

export default function OverviewTab({ data, onNavigate }) {
  if (!data) return null;
  const { kpis, findings, cost_center_summary, monthly_trend, benford_ap } = data;

  const cards = [
    {
      label: "Total Audited Spend (AP)",
      value: formatINR(kpis.total_ap_spend),
      sub: `${kpis.total_ap_invoices.toLocaleString()} invoices • ${kpis.total_purchase_orders.toLocaleString()} POs`,
      icon: IndianRupee,
      accent: "text-slate-800 bg-slate-100",
    },
    {
      label: "Flagged Financial Exposure",
      value: formatINR(kpis.total_flagged_exposure),
      sub: `${kpis.total_findings_count} control exceptions across 6 findings`,
      icon: ShieldAlert,
      accent: "text-rose-700 bg-rose-50",
    },
    {
      label: "Recoverable Duplicate Leakage",
      value: formatINR(kpis.recoverable_duplicate_leakage),
      sub: `${kpis.ml_anomalies_count} ML-flagged high-risk AP invoices`,
      icon: AlertTriangle,
      accent: "text-amber-700 bg-amber-50",
    },
    {
      label: "Benford's Law AP Conformity",
      value: benford_ap.conformity,
      sub: `MAD: ${benford_ap.mad} • Chi²: ${benford_ap.chi_square} (p=${benford_ap.p_value})`,
      icon: Activity,
      accent:
        benford_ap.mad > 0.015
          ? "text-rose-700 bg-rose-50"
          : "text-emerald-700 bg-emerald-50",
    },
  ];

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div
              key={c.label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
                    {c.label}
                  </p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">{c.value}</p>
                </div>
                <span className={`rounded-lg p-2.5 ${c.accent}`}>
                  <Icon className="h-5 w-5" />
                </span>
              </div>
              <p className="mt-3 text-xs text-slate-500">{c.sub}</p>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Monthly AP Spend &amp; ML Anomaly Velocity
              </h3>
              <p className="text-xs text-slate-500">
                Tracks disbursement volume (INR) against Isolation Forest flags
              </p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={monthly_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis
                  yAxisId="left"
                  tickFormatter={(v) => `${(v / 1e6).toFixed(1)}M`}
                  tick={{ fontSize: 11 }}
                />
                <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(val, name) =>
                    name === "Spend (INR)" ? formatINR(val) : val
                  }
                />
                <Bar
                  yAxisId="left"
                  dataKey="spend"
                  name="Spend (INR)"
                  fill="#1e293b"
                  radius={[4, 4, 0, 0]}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="anomalies"
                  name="ML Anomalies"
                  stroke="#e11d48"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-900">
              Cost-Center Risk Heatmap (Avg ML Risk Score)
            </h3>
            <p className="text-xs text-slate-500">
              Identifies business units requiring targeted substantive audit testing
            </p>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cost_center_summary} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                <YAxis
                  dataKey="cost_center"
                  type="category"
                  width={135}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip />
                <Bar
                  dataKey="avg_risk_score"
                  name="Avg Risk Score"
                  fill="#0284c7"
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Priority Findings Summary */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Audit Committee Priority Findings
            </h3>
            <p className="text-xs text-slate-500">
              Ranked by control severity and financial exposure
            </p>
          </div>
          <button
            onClick={() => onNavigate("findings")}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            Inspect 5-Cs Workpapers <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2.5 pr-4">ID</th>
                <th className="py-2.5 pr-4">Finding</th>
                <th className="py-2.5 pr-4">Category</th>
                <th className="py-2.5 pr-4">Severity</th>
                <th className="py-2.5 pr-4 text-right">Exceptions</th>
                <th className="py-2.5 text-right">Exposure (INR)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {findings.map((f) => (
                <tr key={f.finding_id} className="hover:bg-slate-50">
                  <td className="py-3 pr-4 font-mono text-xs font-semibold text-slate-700">
                    {f.finding_id}
                  </td>
                  <td className="py-3 pr-4 font-medium text-slate-900">{f.title}</td>
                  <td className="py-3 pr-4 text-slate-600">{f.category}</td>
                  <td className="py-3 pr-4">
                    <span
                      className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        SEVERITY_BADGE[f.severity] || "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {f.severity}
                    </span>
                  </td>
                  <td className="py-3 pr-4 text-right font-medium text-slate-800">
                    {f.affected_count}
                  </td>
                  <td className="py-3 text-right font-semibold text-slate-900">
                    {formatINR(f.financial_exposure)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
