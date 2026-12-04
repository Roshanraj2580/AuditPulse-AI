import React, { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { formatINR } from "../api";

export default function ForensicsTab({ forensics }) {
  const [benfordSource, setBenfordSource] = useState("ap_invoices");
  const [ccFilter, setCcFilter] = useState("All");
  const [searchTerm, setSearchTerm] = useState("");

  if (!forensics) return null;

  const benData = forensics.benford[benfordSource];
  const costCenters = [
    "All",
    ...Array.from(new Set(forensics.ml_anomalies.map((r) => r.cost_center))),
  ];

  const filteredAnomalies = forensics.ml_anomalies.filter((r) => {
    const matchCc = ccFilter === "All" || r.cost_center === ccFilter;
    const q = searchTerm.trim().toLowerCase();
    const matchQ =
      !q ||
      r.invoice_id.toLowerCase().includes(q) ||
      r.vendor_name.toLowerCase().includes(q) ||
      r.anomaly_reasons.toLowerCase().includes(q);
    return matchCc && matchQ;
  });

  return (
    <div className="space-y-6">
      {/* Benford's Law Section */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Benford&apos;s Law First-Digit Forensic Diagnostics
            </h3>
            <p className="text-xs text-slate-500">
              Compares observed leading-digit frequencies against expected logarithmic distribution
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setBenfordSource("ap_invoices")}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                benfordSource === "ap_invoices"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700"
              }`}
            >
              AP Invoices
            </button>
            <button
              onClick={() => setBenfordSource("gl_entries")}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                benfordSource === "gl_entries"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700"
              }`}
            >
              GL Journal Entries
            </button>
          </div>
        </div>

        <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <p className="text-xs text-slate-500">Sample Size</p>
            <p className="text-lg font-bold text-slate-900">
              {benData.sample_size.toLocaleString()}
            </p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <p className="text-xs text-slate-500">Nigrini MAD</p>
            <p className="text-lg font-bold text-slate-900">{benData.mad}</p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <p className="text-xs text-slate-500">Conformity</p>
            <p className="text-sm font-bold text-slate-900 mt-1">{benData.conformity}</p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 border border-slate-200">
            <p className="text-xs text-slate-500">Spike Digits (Z &gt; 1.96)</p>
            <p className="text-lg font-bold text-rose-700">
              {benData.flagged_digits.length ? benData.flagged_digits.join(", ") : "None"}
            </p>
          </div>
        </div>

        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={benData.digits}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="digit" />
              <YAxis unit="%" tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="observed_pct" name="Observed %" fill="#0284c7" radius={[4, 4, 0, 0]} />
              <Bar dataKey="expected_pct" name="Benford Expected %" fill="#94a3b8" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Isolation Forest & Z-Score Explorer */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              ML Anomaly Explorer (Isolation Forest + Modified Z-Score)
            </h3>
            <p className="text-xs text-slate-500">
              Multivariate scoring across spend magnitude, vendor median ratio, posting hour, and PO backing
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              placeholder="Search invoice, vendor, reason..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-slate-500 focus:outline-none"
            />
            <select
              value={ccFilter}
              onChange={(e) => setCcFilter(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs bg-white"
            >
              {costCenters.map((cc) => (
                <option key={cc} value={cc}>
                  {cc}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="overflow-x-auto max-h-96">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 bg-slate-100 text-slate-600 uppercase">
              <tr>
                <th className="p-2.5">Invoice ID</th>
                <th className="p-2.5">Vendor</th>
                <th className="p-2.5">Cost Center</th>
                <th className="p-2.5">Date</th>
                <th className="p-2.5 text-right">Amount</th>
                <th className="p-2.5 text-right">Risk Score</th>
                <th className="p-2.5">Explainable Signals</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredAnomalies.slice(0, 40).map((r) => (
                <tr key={r.invoice_id} className="hover:bg-slate-50">
                  <td className="p-2.5 font-mono font-semibold text-slate-800">{r.invoice_id}</td>
                  <td className="p-2.5 font-medium text-slate-900">{r.vendor_name}</td>
                  <td className="p-2.5 text-slate-600">{r.cost_center}</td>
                  <td className="p-2.5 text-slate-500">{r.invoice_date}</td>
                  <td className="p-2.5 text-right font-semibold text-slate-900">
                    {formatINR(r.amount)}
                  </td>
                  <td className="p-2.5 text-right">
                    <span
                      className={`inline-block rounded-full px-2 py-0.5 font-bold ${
                        r.ml_risk_score >= 75
                          ? "bg-rose-100 text-rose-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {r.ml_risk_score}
                    </span>
                  </td>
                  <td className="p-2.5 text-slate-700">{r.anomaly_reasons}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Duplicate Invoices & Risky GL side-by-side */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">
            Exact &amp; Fuzzy Duplicate Invoices ({forensics.duplicates.length})
          </h3>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-100 text-slate-600 uppercase">
                <tr>
                  <th className="p-2">Vendor</th>
                  <th className="p-2">Original / Duplicate</th>
                  <th className="p-2">Type</th>
                  <th className="p-2 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {forensics.duplicates.slice(0, 20).map((d) => (
                  <tr key={d.duplicate_invoice_id} className="hover:bg-slate-50">
                    <td className="p-2 font-medium text-slate-900">{d.vendor_name}</td>
                    <td className="p-2 font-mono text-slate-700">
                      {d.original_invoice_number} / {d.duplicate_invoice_number}
                    </td>
                    <td className="p-2">
                      <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[11px] font-medium text-rose-700">
                        {d.duplicate_type} ({d.similarity_score}%)
                      </span>
                    </td>
                    <td className="p-2 text-right font-semibold text-slate-900">
                      {formatINR(d.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">
            Off-Hours &amp; Weekend Manual GL Overrides ({forensics.risky_gl.length})
          </h3>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-100 text-slate-600 uppercase">
                <tr>
                  <th className="p-2">Entry ID</th>
                  <th className="p-2">Posting TS</th>
                  <th className="p-2">Signals</th>
                  <th className="p-2 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {forensics.risky_gl.slice(0, 20).map((g) => (
                  <tr key={g.entry_id} className="hover:bg-slate-50">
                    <td className="p-2 font-mono font-semibold text-slate-800">{g.entry_id}</td>
                    <td className="p-2 text-slate-600">{g.posting_ts}</td>
                    <td className="p-2 text-amber-800">{g.risk_signals.join(", ")}</td>
                    <td className="p-2 text-right font-semibold text-slate-900">
                      {formatINR(g.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
