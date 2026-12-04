"""Tool registry exposed to the AuditPulse AI Copilot."""

from __future__ import annotations

from typing import Any
from backend.agent.policy_rag import PolicyKnowledgeBase
from backend.analytics.engine import AuditEngine
from backend.data.db import run_readonly_sql


class AuditToolkit:
    """Callable analytical, SQL, and policy tools for the Audit Agent."""

    def __init__(self, engine: AuditEngine, policy_kb: PolicyKnowledgeBase):
        self.engine = engine
        self.policy_kb = policy_kb

    def get_audit_kpis(self) -> dict[str, Any]:
        """Return executive KPIs and summary of all 6 internal audit findings."""
        audit = self.engine.run_full_audit()
        return {
            "kpis": audit["kpis"],
            "findings_summary": [
                {
                    "finding_id": f["finding_id"],
                    "title": f["title"],
                    "severity": f["severity"],
                    "affected_count": f["affected_count"],
                    "financial_exposure": f["financial_exposure"],
                }
                for f in audit["findings"]
            ],
        }

    def query_ledger_sql(self, sql: str) -> dict[str, Any]:
        """Execute a read-only SELECT SQL query on DuckDB (tables: ap_invoices, purchase_orders, gl_journal_entries, vendors, employees, v_ap_enriched)."""
        try:
            df = run_readonly_sql(sql, db_path=self.engine.db_path, limit=25)
            return {
                "row_count": len(df),
                "columns": list(df.columns),
                "rows": df.head(20).to_dict("records"),
            }
        except Exception as exc:
            return {"error": str(exc)}

    def get_benford_diagnostics(self) -> dict[str, Any]:
        """Return Benford's Law first-digit Chi-square, MAD conformity, and flagged threshold digits."""
        audit = self.engine.run_full_audit()
        return audit["benford"]

    def get_duplicate_invoices(self, limit: int = 10) -> dict[str, Any]:
        """Return top exact and fuzzy near-duplicate AP invoice pairs sorted by INR amount."""
        audit = self.engine.run_full_audit()
        dups = audit["duplicates"][: int(limit)]
        return {
            "total_duplicates": len(audit["duplicates"]),
            "total_exposure": sum(d["amount"] for d in audit["duplicates"]),
            "records": dups,
        }

    def get_split_po_clusters(self, limit: int = 10) -> dict[str, Any]:
        """Return Purchase Order splitting clusters within 72h that evade approval limits."""
        audit = self.engine.run_full_audit()
        clusters = audit["split_pos"][: int(limit)]
        return {
            "total_clusters": len(audit["split_pos"]),
            "total_exposure": sum(c["combined_amount"] for c in audit["split_pos"]),
            "clusters": clusters,
        }

    def get_sod_conflicts(self, limit: int = 10) -> dict[str, Any]:
        """Return Segregation of Duties conflicts across AP and GL workflows."""
        audit = self.engine.run_full_audit()
        sod = audit["sod_violations"][: int(limit)]
        return {
            "total_conflicts": len(audit["sod_violations"]),
            "total_exposure": sum(v["amount"] for v in audit["sod_violations"]),
            "records": sod,
        }

    def get_risky_gl_entries(self, limit: int = 10) -> dict[str, Any]:
        """Return manual GL journal entries posted on weekends, off-hours, or round numbers."""
        audit = self.engine.run_full_audit()
        entries = audit["risky_gl"][: int(limit)]
        return {
            "total_flagged_gl": len(audit["risky_gl"]),
            "total_exposure": sum(g["amount"] for g in audit["risky_gl"]),
            "entries": entries,
        }

    def get_vendor_risk_profile(self, vendor_query: str) -> dict[str, Any]:
        """Look up risk signals, spend, bank-sharing, and anomalies for a vendor ID or name."""
        audit = self.engine.run_full_audit()
        q = vendor_query.strip().lower()
        matches = [
            v for v in audit["high_risk_vendors"]
            if q in v["vendor_id"].lower() or q in v["vendor_name"].lower()
        ]
        if matches:
            return {"matches": matches[:5]}
        # Fallback to SQL search across all vendors
        sql = f"""
            SELECT v.vendor_id, v.vendor_name, v.category, v.status,
                   COUNT(i.invoice_id) AS invoice_count,
                   ROUND(COALESCE(SUM(i.amount), 0), 2) AS total_spend
            FROM vendors v
            LEFT JOIN ap_invoices i ON v.vendor_id = i.vendor_id
            WHERE LOWER(v.vendor_id) LIKE '%{q.replace("'", "")}%'
               OR LOWER(v.vendor_name) LIKE '%{q.replace("'", "")}%'
            GROUP BY 1, 2, 3, 4
            LIMIT 5
        """
        return self.query_ledger_sql(sql)

    def lookup_audit_policy(self, query: str) -> dict[str, Any]:
        """Search Corporate Procurement, AP SOP, and ICFR GL policies for audit criteria."""
        hits = self.policy_kb.search(query, top_k=3)
        return {"policy_sections": hits}

    def draft_audit_memo(self, topic: str) -> dict[str, Any]:
        """Return a structured 5-Cs Internal Audit Advisory Memo for a given topic."""
        audit = self.engine.run_full_audit()
        t = topic.lower()
        for f in audit["findings"]:
            if any(k in t for k in [f["finding_id"].lower(), f["category"].lower().split()[0], f["title"].lower().split()[0]]):
                return {"memo": f}
        if "dup" in t:
            return {"memo": audit["findings"][0]}
        if "split" in t or "po" in t:
            return {"memo": audit["findings"][1]}
        if "sod" in t or "segregation" in t:
            return {"memo": audit["findings"][2]}
        if "gl" in t or "journal" in t or "weekend" in t:
            return {"memo": audit["findings"][3]}
        if "vendor" in t or "bank" in t or "dormant" in t:
            return {"memo": audit["findings"][4]}
        if "gst" in t or "tax" in t:
            return {"memo": audit["findings"][5]}
        return {"executive_summary": audit["kpis"], "top_findings": audit["findings"][:3]}
