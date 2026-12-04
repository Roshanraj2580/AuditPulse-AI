import React, { useState } from "react";
import { UploadCloud, RotateCcw } from "lucide-react";
import { api, formatINR } from "../api";

export default function VendorsControlsTab({ controls, onDatasetChanged }) {
  const [uploadStatus, setUploadStatus] = useState("");
  const [busy, setBusy] = useState(false);

  if (!controls) return null;

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setUploadStatus("");
    try {
      const res = await api.uploadInvoicesCsv(file);
      setUploadStatus(
        `Ingested ${res.rows_added} invoices. Total AP invoices: ${res.total_ap_invoices.toLocaleString()} | Updated exposure: ${formatINR(res.total_flagged_exposure)}`
      );
      await onDatasetChanged();
    } catch (err) {
      setUploadStatus(`Error: ${err.message}`);
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  const handleReset = async () => {
    setBusy(true);
    setUploadStatus("");
    try {
      await api.resetAudit();
      setUploadStatus("Restored baseline FY26 ERP audit dataset.");
      await onDatasetChanged();
    } catch (err) {
      setUploadStatus(`Error: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Live Batch Ingestion Panel */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Ad-Hoc Invoice Batch Ingestion (CSV Audit Pipeline)
          </h3>
          <p className="text-xs text-slate-500">
            Upload a custom AP CSV (`invoice_id, invoice_number, vendor_id, invoice_date, amount`) to re-run DuckDB &amp; ML scoring live.
          </p>
          {uploadStatus && (
            <p className="mt-2 text-xs font-medium text-sky-800">{uploadStatus}</p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800">
            <UploadCloud className="h-4 w-4" />
            {busy ? "Processing..." : "Upload CSV"}
            <input
              type="file"
              accept=".csv"
              disabled={busy}
              onChange={handleFileUpload}
              className="hidden"
            />
          </label>
          <button
            onClick={handleReset}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Baseline
          </button>
        </div>
      </div>

      {/* Split PO & SoD */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">
            Split-PO Threshold Structuring ({controls.split_pos.length} Clusters)
          </h3>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-100 text-slate-600 uppercase">
                <tr>
                  <th className="p-2">Vendor</th>
                  <th className="p-2">Window</th>
                  <th className="p-2">POs</th>
                  <th className="p-2 text-right">Bypassed Limit</th>
                  <th className="p-2 text-right">Combined</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {controls.split_pos.slice(0, 20).map((s, idx) => (
                  <tr key={idx} className="hover:bg-slate-50">
                    <td className="p-2 font-medium text-slate-900">{s.vendor_name}</td>
                    <td className="p-2 text-slate-600">{s.window_start}</td>
                    <td className="p-2 font-mono text-slate-700">{s.po_ids.join(", ")}</td>
                    <td className="p-2 text-right text-amber-800">
                      {formatINR(s.bypassed_threshold)}
                    </td>
                    <td className="p-2 text-right font-semibold text-slate-900">
                      {formatINR(s.combined_amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">
            Segregation of Duties (SoD) Violations ({controls.sod_violations.length})
          </h3>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-100 text-slate-600 uppercase">
                <tr>
                  <th className="p-2">Record</th>
                  <th className="p-2">Employee</th>
                  <th className="p-2">Conflict Type</th>
                  <th className="p-2 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {controls.sod_violations.slice(0, 20).map((v) => (
                  <tr key={v.record_id} className="hover:bg-slate-50">
                    <td className="p-2 font-mono font-semibold text-slate-800">{v.record_id}</td>
                    <td className="p-2 font-mono text-slate-700">{v.employee_id}</td>
                    <td className="p-2 text-rose-700">{v.conflict_type}</td>
                    <td className="p-2 text-right font-semibold text-slate-900">
                      {formatINR(v.amount)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* High-Risk Vendor Leaderboard & Shared Bank Accounts */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">
            High-Risk Vendor Leaderboard
          </h3>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-100 text-slate-600 uppercase">
                <tr>
                  <th className="p-2">Vendor</th>
                  <th className="p-2">Status</th>
                  <th className="p-2 text-right">Spend</th>
                  <th className="p-2 text-right">Risk Score</th>
                  <th className="p-2">Control Flags</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {controls.high_risk_vendors.slice(0, 20).map((v) => (
                  <tr key={v.vendor_id} className="hover:bg-slate-50">
                    <td className="p-2 font-medium text-slate-900">
                      {v.vendor_name}{" "}
                      <span className="font-mono text-slate-400">({v.vendor_id})</span>
                    </td>
                    <td className="p-2">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${
                          v.status === "DORMANT"
                            ? "bg-rose-100 text-rose-800"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {v.status}
                      </span>
                    </td>
                    <td className="p-2 text-right font-medium text-slate-800">
                      {formatINR(v.total_spend)}
                    </td>
                    <td className="p-2 text-right font-bold text-rose-700">{v.risk_score}</td>
                    <td className="p-2 text-slate-700">{v.flags.join(" • ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Shared Bank Account Clusters
          </h3>
          {controls.compliance.shared_bank_accounts.map((sb) => (
            <div
              key={sb.bank_account_hash}
              className="rounded-lg border border-rose-200 bg-rose-50/50 p-3 text-xs"
            >
              <p className="font-mono font-bold text-rose-900">{sb.bank_account_hash}</p>
              <ul className="mt-1.5 space-y-1 text-slate-700">
                {sb.vendors.map((v) => (
                  <li key={v.vendor_id}>
                    • {v.vendor_name} ({v.vendor_id})
                  </li>
                ))}
              </ul>
            </div>
          ))}
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
            <p className="font-semibold text-slate-800">Compliance Exceptions</p>
            <p className="mt-1 text-slate-600">
              Dormant Vendor Payments:{" "}
              <strong>{controls.compliance.dormant_vendor_payments.length}</strong>
            </p>
            <p className="text-slate-600">
              Non-PO Invoices &gt; INR 50k:{" "}
              <strong>{controls.compliance.non_po_high_value.length}</strong>
            </p>
            <p className="text-slate-600">
              GSTIN Mismatches:{" "}
              <strong>{controls.compliance.gst_mismatches.length}</strong>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
