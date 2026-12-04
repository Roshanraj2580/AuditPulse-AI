import React, { useState } from "react";
import { Bot, Send, Terminal, Database } from "lucide-react";
import { api } from "../api";

const SAMPLE_PROMPTS = [
  "Give me an executive audit briefing across all findings",
  "Find duplicate invoice leakage and recommend controls",
  "Check for split purchase order structuring below approval limits",
  "Summarize Segregation of Duties (SoD) violations",
  "Explain Benford's Law deviations on AP invoices",
  "List weekend and off-hours manual GL journal entries",
];

const DEFAULT_SQL = `SELECT cost_center,
       COUNT(*) AS invoice_count,
       ROUND(SUM(amount), 2) AS total_spend_inr
FROM ap_invoices
GROUP BY cost_center
ORDER BY total_spend_inr DESC`;

export default function CopilotTab() {
  const [question, setQuestion] = useState("");
  const [loadingAgent, setLoadingAgent] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hello! I am AuditPulse Copilot. Ask me to investigate duplicate invoices, split POs, SoD conflicts, Benford's Law spikes, or generate an executive 5-Cs audit briefing.",
      trace: [],
      mode: "ready",
    },
  ]);

  const [sql, setSql] = useState(DEFAULT_SQL);
  const [sqlResult, setSqlResult] = useState(null);
  const [sqlError, setSqlError] = useState("");
  const [runningSql, setRunningSql] = useState(false);

  const askCopilot = async (textOverride) => {
    const q = (textOverride ?? question).trim();
    if (!q || loadingAgent) return;
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    if (!textOverride) setQuestion("");
    setLoadingAgent(true);
    try {
      const res = await api.investigate(q);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          trace: res.tool_trace || [],
          mode: res.mode,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: `Error: ${err.message}`, trace: [], mode: "error" },
      ]);
    } finally {
      setLoadingAgent(false);
    }
  };

  const executeSql = async () => {
    setRunningSql(true);
    setSqlError("");
    try {
      const res = await api.runSql(sql, 50);
      setSqlResult(res);
    } catch (err) {
      setSqlError(err.message);
      setSqlResult(null);
    } finally {
      setRunningSql(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
      {/* Left: Agentic Audit Copilot */}
      <div className="xl:col-span-7 flex flex-col rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="border-b border-slate-200 bg-slate-900 px-5 py-3.5 text-white flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Bot className="h-5 w-5 text-sky-400" />
            <div>
              <h3 className="text-sm font-semibold">Agentic Internal Audit Copilot</h3>
              <p className="text-[11px] text-slate-300">
                Multi-step tool calling over DuckDB SQL, Forensic Detectors &amp; Policy RAG
              </p>
            </div>
          </div>
        </div>

        {/* Quick prompts */}
        <div className="flex flex-wrap gap-1.5 border-b border-slate-200 bg-slate-50 px-4 py-2.5">
          {SAMPLE_PROMPTS.map((p) => (
            <button
              key={p}
              onClick={() => askCopilot(p)}
              disabled={loadingAgent}
              className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
            >
              {p}
            </button>
          ))}
        </div>

        {/* Chat History */}
        <div className="flex-1 space-y-4 overflow-y-auto p-5 max-h-[520px]">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`rounded-xl p-4 text-sm ${
                m.role === "user"
                  ? "ml-10 bg-slate-900 text-white"
                  : "mr-4 border border-slate-200 bg-slate-50 text-slate-900"
              }`}
            >
              <div className="whitespace-pre-wrap leading-relaxed">{m.text}</div>

              {m.trace && m.trace.length > 0 && (
                <div className="mt-3 border-t border-slate-200 pt-2.5">
                  <p className="mb-1.5 flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <Terminal className="h-3.5 w-3.5" /> Agent Tool Trace ({m.mode})
                  </p>
                  <div className="space-y-1">
                    {m.trace.map((t, idx) => (
                      <div
                        key={idx}
                        className="rounded bg-white px-2.5 py-1.5 text-[11px] border border-slate-200 text-slate-700"
                      >
                        <span className="font-mono font-semibold text-sky-700">
                          {t.tool}()
                        </span>{" "}
                        → {t.summary}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
          {loadingAgent && (
            <div className="text-xs font-medium text-slate-500 animate-pulse">
              Copilot is querying DuckDB and audit policies...
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            askCopilot();
          }}
          className="flex items-center gap-2 border-t border-slate-200 bg-white p-3"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about duplicate invoices, split POs, SoD, Benford's Law, or vendor risk..."
            className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2 text-sm focus:border-slate-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loadingAgent || !question.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Send className="h-4 w-4" /> Ask
          </button>
        </form>
      </div>

      {/* Right: Read-Only DuckDB SQL Workbench */}
      <div className="xl:col-span-5 flex flex-col rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="border-b border-slate-200 bg-slate-100 px-5 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-slate-700" />
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                DuckDB Audit SQL Workbench
              </h3>
              <p className="text-[11px] text-slate-500">
                Tables: ap_invoices, purchase_orders, gl_journal_entries, vendors, employees
              </p>
            </div>
          </div>
          <button
            onClick={executeSql}
            disabled={runningSql}
            className="rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-800"
          >
            {runningSql ? "Running..." : "Run SQL"}
          </button>
        </div>

        <div className="p-4 space-y-3 flex-1 flex flex-col">
          <textarea
            value={sql}
            onChange={(e) => setSql(e.target.value)}
            rows={7}
            className="w-full rounded-lg border border-slate-300 bg-slate-950 p-3 font-mono text-xs text-emerald-300 focus:outline-none"
          />
          {sqlError && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-700">
              {sqlError}
            </div>
          )}
          {sqlResult && (
            <div className="flex-1 overflow-auto max-h-80 rounded-lg border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-100 text-slate-600">
                  <tr>
                    {sqlResult.columns.map((c) => (
                      <th key={c} className="p-2 font-semibold">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sqlResult.rows.map((row, idx) => (
                    <tr key={idx} className="hover:bg-slate-50">
                      {sqlResult.columns.map((c) => (
                        <td key={c} className="p-2 font-mono text-slate-800">
                          {String(row[c] ?? "")}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
