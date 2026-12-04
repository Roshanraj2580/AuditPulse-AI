"""Agentic Audit Copilot with Gemini function-calling and deterministic local fallback."""

from __future__ import annotations

import json
from typing import Any

from backend.agent.policy_rag import PolicyKnowledgeBase
from backend.agent.tools import AuditToolkit
from backend.analytics.engine import AuditEngine
from backend.config import GEMINI_API_KEY, GEMINI_MODEL


class AuditCopilot:
    """Multi-step AI Audit Agent that investigates ERP data and cites SOPs."""

    def __init__(self, engine: AuditEngine, policy_kb: PolicyKnowledgeBase):
        self.engine = engine
        self.policy_kb = policy_kb
        self.toolkit = AuditToolkit(engine, policy_kb)

    def investigate(self, question: str) -> dict[str, Any]:
        if GEMINI_API_KEY:
            try:
                return self._run_gemini_agent(question)
            except Exception as exc:
                # Fall back cleanly to local agent while recording fallback reason
                res = self._run_local_agent(question)
                res["note"] = f"Executed via local audit agent (Gemini fallback: {exc})"
                return res
        return self._run_local_agent(question)

    def _run_gemini_agent(self, question: str) -> dict[str, Any]:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY)
        tool_funcs = [
            self.toolkit.get_audit_kpis,
            self.toolkit.query_ledger_sql,
            self.toolkit.get_benford_diagnostics,
            self.toolkit.get_duplicate_invoices,
            self.toolkit.get_split_po_clusters,
            self.toolkit.get_sod_conflicts,
            self.toolkit.get_risky_gl_entries,
            self.toolkit.get_vendor_risk_profile,
            self.toolkit.lookup_audit_policy,
            self.toolkit.draft_audit_memo,
        ]
        tool_map = {fn.__name__: fn for fn in tool_funcs}

        system_prompt = (
            "You are AuditPulse Copilot, a Senior Internal Audit & Financial Advisory AI Agent. "
            "Always ground answers in real numbers from the toolkit and cite applicable policy sections "
            "(POL-PROC-2026, SOP-AP-04, ICFR-GL-09). Present findings concisely in business language "
            "using INR figures and actionable management recommendations."
        )

        contents: list[Any] = [question]
        tool_trace: list[dict] = []

        for _ in range(5):
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=tool_funcs,
                    temperature=0.2,
                ),
            )

            fn_calls = response.function_calls
            if not fn_calls:
                return {
                    "mode": f"gemini ({GEMINI_MODEL})",
                    "answer": response.text or "Investigation complete.",
                    "tool_trace": tool_trace,
                }

            contents.append(response.candidates[0].content)
            fn_responses = []
            for call in fn_calls:
                fn = tool_map.get(call.name)
                args = dict(call.args or {})
                result = fn(**args) if fn else {"error": f"Unknown tool {call.name}"}
                tool_trace.append({
                    "tool": call.name,
                    "args": args,
                    "summary": self._summarize_tool_output(call.name, result),
                })
                fn_responses.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response={"result": json.loads(json.dumps(result, default=str))},
                    )
                )
            contents.append(types.Content(role="user", parts=fn_responses))

        return {
            "mode": f"gemini ({GEMINI_MODEL})",
            "answer": "Reached maximum investigation steps. Review tool trace above for retrieved evidence.",
            "tool_trace": tool_trace,
        }

    def _run_local_agent(self, question: str) -> dict[str, Any]:
        """Deterministic multi-step agent planner that runs real toolkit calls without requiring an API key."""
        q = question.lower()
        trace: list[dict] = []

        def call_tool(name: str, **kwargs: Any) -> Any:
            fn = getattr(self.toolkit, name)
            res = fn(**kwargs)
            trace.append({
                "tool": name,
                "args": kwargs,
                "summary": self._summarize_tool_output(name, res),
            })
            return res

        sections: list[str] = []

        if any(k in q for k in ("duplicate", "double", "leakage", "same invoice")):
            dups = call_tool("get_duplicate_invoices", limit=5)
            pol = call_tool("lookup_audit_policy", query="duplicate invoice 3-point screening")
            memo = call_tool("draft_audit_memo", topic="duplicate")
            top = dups["records"][:3]
            lines = [
                f"**Duplicate Invoice Leakage Assessment:** Detected **{dups['total_duplicates']}** exact/near-duplicate invoice pairs representing **INR {dups['total_exposure']:,.0f}** in recoverable AP exposure.",
                "",
                "**Top Flagged Pairs:**",
            ]
            for r in top:
                lines.append(
                    f"- `{r['duplicate_invoice_id']}` ({r['duplicate_invoice_number']}) vs `{r['original_invoice_id']}` ({r['original_invoice_number']}) — **{r['vendor_name']}**, **INR {r['amount']:,.0f}** ({r['duplicate_type']}, {r['day_gap']}d gap, {r['similarity_score']}% match)"
                )
            lines.append(f"\n**Policy Criteria:** {pol['policy_sections'][0]['doc_title']} ({pol['policy_sections'][0]['section']})")
            lines.append(f"**Advisory Action:** {memo['memo']['recommendation']}")
            sections.append("\n".join(lines))

        elif any(k in q for k in ("split", "structuring", "threshold", "purchase order", "po")):
            splits = call_tool("get_split_po_clusters", limit=5)
            pol = call_tool("lookup_audit_policy", query="split purchase order approval threshold")
            memo = call_tool("draft_audit_memo", topic="split_po")
            lines = [
                f"**Split-PO Structuring Analysis:** Identified **{splits['total_clusters']}** PO clusters within 72-hour windows totaling **INR {splits['total_exposure']:,.0f}** designed to stay under single-PO approval limits.",
                "",
                "**Highest-Exposure Clusters:**",
            ]
            for c in splits["clusters"][:3]:
                lines.append(
                    f"- **{c['vendor_name']}** ({c['cost_center']}): {c['po_count']} POs ({', '.join(c['po_ids'])}) totaling **INR {c['combined_amount']:,.0f}** bypassing INR {c['bypassed_threshold']:,.0f} limit"
                )
            lines.append(f"\n**Policy Criteria:** {pol['policy_sections'][0]['doc_title']} ({pol['policy_sections'][0]['section']})")
            lines.append(f"**Advisory Action:** {memo['memo']['recommendation']}")
            sections.append("\n".join(lines))

        elif any(k in q for k in ("sod", "segregation", "same employee", "self-approv")):
            sod = call_tool("get_sod_conflicts", limit=5)
            pol = call_tool("lookup_audit_policy", query="segregation of duties creator approver")
            memo = call_tool("draft_audit_memo", topic="sod")
            lines = [
                f"**Segregation of Duties (SoD) Control Testing:** Found **{sod['total_conflicts']}** SoD conflicts across AP & GL totaling **INR {sod['total_exposure']:,.0f}**.",
                "",
                "**Sample Control Failures:**",
            ]
            for r in sod["records"][:4]:
                lines.append(
                    f"- `{r['record_id']}` ({r['domain']}) — Employee `{r['employee_id']}` | **INR {r['amount']:,.0f}** | {r['conflict_type']}"
                )
            lines.append(f"\n**Policy Criteria:** {pol['policy_sections'][0]['doc_title']} ({pol['policy_sections'][0]['section']})")
            lines.append(f"**Advisory Action:** {memo['memo']['recommendation']}")
            sections.append("\n".join(lines))

        elif any(k in q for k in ("benford", "digit", "statistical", "distribution")):
            ben = call_tool("get_benford_diagnostics")
            pol = call_tool("lookup_audit_policy", query="Benford law MAD conformity")
            ap_b = ben["ap_invoices"]
            gl_b = ben["gl_entries"]
            lines = [
                f"**Benford's Law First-Digit Forensics:**",
                f"- **AP Invoices (n={ap_b['sample_size']:,}):** MAD = **{ap_b['mad']:.5f}** (`{ap_b['conformity']}`), Chi-square = {ap_b['chi_square']}, p = {ap_b['p_value']}. Spike digits: `{ap_b['flagged_digits'] or 'None'}`.",
                f"- **GL Entries (n={gl_b['sample_size']:,}):** MAD = **{gl_b['mad']:.5f}** (`{gl_b['conformity']}`), Chi-square = {gl_b['chi_square']}, p = {gl_b['p_value']}.",
                "",
                "Digits 4 and 9 spikes in AP typically indicate invoice structuring right below INR 50,000 and INR 1,00,000 approval ceilings.",
                f"\n**Policy Reference:** {pol['policy_sections'][0]['doc_title']} ({pol['policy_sections'][0]['section']})",
            ]
            sections.append("\n".join(lines))

        elif any(k in q for k in ("gl", "journal", "weekend", "off-hour", "override")):
            gl = call_tool("get_risky_gl_entries", limit=5)
            pol = call_tool("lookup_audit_policy", query="manual journal weekend off-hours override")
            lines = [
                f"**General Ledger Override Review:** Flagged **{gl['total_flagged_gl']}** high-risk manual journal entries totaling **INR {gl['total_exposure']:,.0f}**.",
                "",
                "**Top Flagged Journals:**",
            ]
            for e in gl["entries"][:4]:
                lines.append(
                    f"- `{e['entry_id']}` ({e['posting_ts']}) — **{e['account_name']}**, **INR {e['amount']:,.0f}** | Signals: {', '.join(e['risk_signals'])}"
                )
            lines.append(f"\n**Policy Criteria:** {pol['policy_sections'][0]['doc_title']} ({pol['policy_sections'][0]['section']})")
            sections.append("\n".join(lines))

        elif any(k in q for k in ("vendor", "bank", "dormant", "collusion", "gst")):
            sql_res = call_tool(
                "query_ledger_sql",
                sql="""
                    SELECT v.vendor_id, v.vendor_name, v.status, COUNT(i.invoice_id) AS inv_cnt,
                           ROUND(SUM(i.amount), 2) AS total_spend
                    FROM vendors v
                    JOIN ap_invoices i ON v.vendor_id = i.vendor_id
                    GROUP BY 1, 2, 3
                    ORDER BY total_spend DESC
                    LIMIT 5
                """,
            )
            pol = call_tool("lookup_audit_policy", query="shared bank account dormant vendor GSTIN")
            memo = call_tool("draft_audit_memo", topic="vendor")
            lines = [
                f"**Vendor Master & Compliance Risk Review:** {memo['memo']['condition']}",
                f"- **Effect:** {memo['memo']['effect']}",
                f"- **Top Spend Vendors Queried via SQL:** " + ", ".join(f"{r['vendor_name']} (INR {r['total_spend']:,.0f})" for r in sql_res.get("rows", [])[:3]),
                f"- **Policy Criteria:** {pol['policy_sections'][0]['doc_title']} ({pol['policy_sections'][0]['section']})",
                f"- **Recommendation:** {memo['memo']['recommendation']}",
            ]
            sections.append("\n".join(lines))

        else:
            # Executive audit briefing across all systems
            kpis_res = call_tool("get_audit_kpis")
            sql_res = call_tool(
                "query_ledger_sql",
                sql="""
                    SELECT cost_center, COUNT(*) AS invoices, ROUND(SUM(amount), 2) AS total_spend
                    FROM ap_invoices
                    GROUP BY cost_center
                    ORDER BY total_spend DESC
                    LIMIT 5
                """,
            )
            pol = call_tool("lookup_audit_policy", query="internal control segregation approval")
            k = kpis_res["kpis"]
            lines = [
                f"**Executive Internal Audit Briefing:** Audited **{k['total_ap_invoices']:,}** AP invoices (INR {k['total_ap_spend']:,.0f}), **{k['total_purchase_orders']:,}** POs, and **{k['total_gl_entries']:,}** GL entries.",
                f"- **Total Flagged Financial Exposure:** **INR {k['total_flagged_exposure']:,.0f}** across **{k['total_findings_count']}** control exceptions.",
                f"- **Recoverable Duplicate Leakage:** **INR {k['recoverable_duplicate_leakage']:,.0f}**.",
                f"- **Benford's Law AP Conformity:** `{k['benford_ap_conformity']}` (MAD = {k['benford_ap_mad']}).",
                "",
                "**Priority Findings:**",
            ]
            for f in kpis_res["findings_summary"][:4]:
                lines.append(f"- **[{f['severity']}] {f['finding_id']} — {f['title']}**: {f['affected_count']} exceptions (INR {f['financial_exposure']:,.0f})")
            if sql_res.get("rows"):
                top_cc = sql_res["rows"][0]
                lines.append(f"\n**Highest-Spend Cost Center (DuckDB SQL):** {top_cc['cost_center']} with INR {top_cc['total_spend']:,.0f} across {top_cc['invoices']} invoices.")
            if pol.get("policy_sections"):
                lines.append(f"**Governing Policy Referenced:** {pol['policy_sections'][0]['doc_title']}")
            sections.append("\n".join(lines))

        return {
            "mode": "local-audit-agent",
            "answer": "\n".join(sections),
            "tool_trace": trace,
        }

    @staticmethod
    def _summarize_tool_output(tool_name: str, result: dict[str, Any]) -> str:
        if "error" in result:
            return f"Error: {result['error']}"
        if tool_name == "get_audit_kpis":
            k = result["kpis"]
            return f"Exposure INR {k['total_flagged_exposure']:,.0f} across {k['total_findings_count']} exceptions"
        if tool_name == "query_ledger_sql":
            return f"Returned {result.get('row_count', 0)} SQL rows"
        if tool_name == "get_duplicate_invoices":
            return f"{result['total_duplicates']} duplicate pairs (INR {result['total_exposure']:,.0f})"
        if tool_name == "get_split_po_clusters":
            return f"{result['total_clusters']} split-PO clusters (INR {result['total_exposure']:,.0f})"
        if tool_name == "get_sod_conflicts":
            return f"{result['total_conflicts']} SoD conflicts (INR {result['total_exposure']:,.0f})"
        if tool_name == "get_risky_gl_entries":
            return f"{result['total_flagged_gl']} risky GL entries (INR {result['total_exposure']:,.0f})"
        if tool_name == "get_benford_diagnostics":
            return f"AP MAD={result['ap_invoices']['mad']} ({result['ap_invoices']['conformity']})"
        if tool_name == "lookup_audit_policy":
            secs = [s["section"] for s in result.get("policy_sections", [])]
            return f"Matched sections: {', '.join(secs)}"
        return "Completed"
