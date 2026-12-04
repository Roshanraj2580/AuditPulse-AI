"""Unified AuditEngine aggregating all forensic detectors and 5-Cs advisory findings."""

from __future__ import annotations

from pathlib import Path
import pandas as pd

from backend.analytics.benford import analyze_benford
from backend.analytics.controls import (
    detect_risky_gl_entries,
    detect_sod_violations,
    detect_split_pos,
    detect_vendor_and_compliance_issues,
)
from backend.analytics.duplicates import detect_duplicate_invoices
from backend.analytics.ml_anomaly import score_ap_anomalies
from backend.data.db import get_connection


class AuditEngine:
    """Runs end-to-end financial forensics and prepares structured advisory outputs."""

    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path
        self._cache: dict | None = None

    def invalidate(self) -> None:
        self._cache = None

    def run_full_audit(self, force_refresh: bool = False) -> dict:
        if self._cache is not None and not force_refresh:
            return self._cache

        con = get_connection(self.db_path, read_only=True)
        try:
            ap_df = con.execute("SELECT * FROM v_ap_enriched").fetchdf()
            vendors_df = con.execute("SELECT * FROM vendors").fetchdf()
            pos_df = con.execute("SELECT * FROM purchase_orders").fetchdf()
            gl_df = con.execute("SELECT * FROM gl_journal_entries").fetchdf()
            employees_df = con.execute("SELECT * FROM employees").fetchdf()
        finally:
            con.close()

        benford_ap = analyze_benford(ap_df["amount"], label="AP Invoices")
        benford_gl = analyze_benford(gl_df["amount"], label="GL Journal Entries")

        duplicates = detect_duplicate_invoices(ap_df)
        split_pos = detect_split_pos(pos_df, vendors_df)
        sod_violations = detect_sod_violations(ap_df, gl_df)
        risky_gl = detect_risky_gl_entries(gl_df)
        compliance = detect_vendor_and_compliance_issues(ap_df, vendors_df)
        scored_ap = score_ap_anomalies(ap_df)

        ml_anomalies = scored_ap[scored_ap["is_ml_anomaly"]].sort_values(
            ["ml_risk_score", "amount"], ascending=[False, False]
        )

        # Build 5-Cs Internal Audit Findings (Condition, Criteria, Cause, Effect, Recommendation)
        dup_exposure = round(sum(d["amount"] for d in duplicates), 2)
        split_exposure = round(sum(s["combined_amount"] for s in split_pos), 2)
        sod_exposure = round(sum(v["amount"] for v in sod_violations), 2)
        gl_exposure = round(sum(g["amount"] for g in risky_gl), 2)
        dormant_exposure = round(sum(d["amount"] for d in compliance["dormant_vendor_payments"]), 2)
        gst_exposure = round(sum(g["tax_amount"] for g in compliance["gst_mismatches"]), 2)
        non_po_exposure = round(sum(n["amount"] for n in compliance["non_po_high_value"]), 2)
        ml_top_exposure = round(float(ml_anomalies.head(25)["amount"].sum()), 2)

        findings = [
            {
                "finding_id": "AUD-01",
                "title": "Exact & Near-Duplicate AP Invoice Payments",
                "category": "Accounts Payable Leakage",
                "severity": "Critical",
                "affected_count": len(duplicates),
                "financial_exposure": dup_exposure,
                "condition": f"Identified {len(duplicates)} duplicate or fuzzy near-duplicate invoice pairs paid to the same vendor within a 10-day window (e.g., suffix variants like '-A' or '/REV').",
                "criteria": "SOP-AP-04 Section 1 mandates automated 3-point duplicate screening across exact and fuzzy invoice numbers prior to payment release.",
                "cause": "ERP AP ingestion performs exact string matching on invoice_number only, missing vendor invoice suffixes and re-submissions across close dates.",
                "effect": f"Direct cash leakage of INR {dup_exposure:,.0f} in potentially recoverable duplicate vendor disbursements.",
                "recommendation": "Place immediate vendor credit-note recovery holds on flagged pairs and deploy fuzzy string normalization in AP pre-payment batch validation.",
                "samples": duplicates[:8],
            },
            {
                "finding_id": "AUD-02",
                "title": "Purchase Order Splitting to Bypass Approval Limits",
                "category": "Procurement Control Bypass",
                "severity": "High",
                "affected_count": len(split_pos),
                "financial_exposure": split_exposure,
                "condition": f"Detected {len(split_pos)} vendor/cost-center clusters where multiple POs were raised within 72 hours just below INR 50k or INR 100k approval limits.",
                "criteria": "POL-PROC-2026 Section 2 prohibits splitting single procurement requirements to evade Tier 2/3 delegation of authority.",
                "cause": "PO approval workflow evaluates each requisition independently without aggregating cumulative 72-hour vendor spend.",
                "effect": f"INR {split_exposure:,.0f} committed without required Senior Manager or Director sign-off.",
                "recommendation": "Configure rolling 72-hour vendor+cost-center cumulative threshold checks in the PO approval engine and review flagged clusters with Cost-Center Heads.",
                "samples": split_pos[:8],
            },
            {
                "finding_id": "AUD-03",
                "title": "Segregation of Duties (SoD) Conflicts in P2P & GL",
                "category": "Access & Governance Controls",
                "severity": "Critical",
                "affected_count": len(sod_violations),
                "financial_exposure": sod_exposure,
                "condition": f"Found {len(sod_violations)} transactions where the same employee ID created/onboarded a vendor, PO, or journal and also approved the disbursement or posting.",
                "criteria": "POL-PROC-2026 Section 4 & ICFR-GL-09 Section 2 prohibit preparer-approver overlap across vendor master, PO, AP, and GL.",
                "cause": "Over-provisioned ERP RBAC profiles allow dual-role employees to self-approve transactions during backup coverage.",
                "effect": f"High fraud and unauthorized disbursement risk covering INR {sod_exposure:,.0f} across AP and manual GL entries.",
                "recommendation": "Revoke conflicting RBAC entitlements immediately, enforce system-level creator != approver validation, and re-verify all flagged payouts.",
                "samples": sod_violations[:8],
            },
            {
                "finding_id": "AUD-04",
                "title": "Off-Hours, Weekend & Round-Sum Manual GL Adjustments",
                "category": "ICFR / Management Override Risk",
                "severity": "High",
                "affected_count": len(risky_gl),
                "financial_exposure": gl_exposure,
                "condition": f"Flagged {len(risky_gl)} manual GL journal entries posted on Sundays, late nights (21:00–07:00 IST), or in large round multiples with weak narrations.",
                "criteria": "ICFR-GL-09 Section 1 (ISA 240 / SOX 404) requires 100% substantive review of off-hours and weekend manual journal entries.",
                "cause": "Manual journal posting windows remain unrestricted over weekends without mandatory Controller pre-release workflow.",
                "effect": f"Elevated misstatement and management override exposure of INR {gl_exposure:,.0f} in manual ledger adjustments.",
                "recommendation": "Enforce weekend posting locks for manual journals and obtain supporting working papers for all flagged entries prior to period close.",
                "samples": risky_gl[:8],
            },
            {
                "finding_id": "AUD-05",
                "title": "Vendor Master Collusion (Shared Bank Accounts) & Dormant Payments",
                "category": "Vendor Master Integrity",
                "severity": "High",
                "affected_count": len(compliance["shared_bank_accounts"]) + len(compliance["dormant_vendor_payments"]),
                "financial_exposure": dormant_exposure,
                "condition": f"Detected {len(compliance['shared_bank_accounts'])} bank account hashes shared across multiple vendor IDs and {len(compliance['dormant_vendor_payments'])} payments to DORMANT vendors.",
                "criteria": "POL-PROC-2026 Section 3 forbids duplicate bank accounts across unrelated vendors and requires re-KYC for dormant reactivations.",
                "cause": "Vendor master lacks uniqueness constraints on bank_account_hash and fails to block AP runs to DORMANT status codes.",
                "effect": f"Potential shell-vendor collusion and INR {dormant_exposure:,.0f} paid to unverified dormant entities.",
                "recommendation": "Freeze payments to shared-bank vendor pairs pending Treasury verification and hard-block AP disbursements to DORMANT vendors.",
                "samples": compliance["shared_bank_accounts"] + compliance["dormant_vendor_payments"][:5],
            },
            {
                "finding_id": "AUD-06",
                "title": "Non-PO High-Value Spend & GSTIN Input Tax Credit Mismatches",
                "category": "Tax & Compliance Advisory",
                "severity": "Medium",
                "affected_count": len(compliance["non_po_high_value"]) + len(compliance["gst_mismatches"]),
                "financial_exposure": round(gst_exposure + non_po_exposure, 2),
                "condition": f"Observed {len(compliance['non_po_high_value'])} non-PO invoices above INR 50k and {len(compliance['gst_mismatches'])} invoices where invoice GSTIN mismatches the vendor master.",
                "criteria": "SOP-AP-04 Sections 2 & 3 require PO backing above INR 50k and valid matching 15-digit GSTINs for ITC claims.",
                "cause": "Ad-hoc advisory and expense invoices bypass PO intake, and OCR/manual GSTIN entry is not validated against Vendor Master.",
                "effect": f"INR {gst_exposure:,.0f} in direct GST Input Tax Credit disallowance risk plus INR {non_po_exposure:,.0f} unbudgeted non-PO spend.",
                "recommendation": "Enable automated GSTIN cross-check against Vendor Master at invoice capture and enforce No-PO-No-Pay above INR 50,000.",
                "samples": compliance["gst_mismatches"][:5] + compliance["non_po_high_value"][:5],
            },
        ]

        total_ap_spend = round(float(ap_df["amount"].sum()), 2)
        total_gl_volume = round(float(gl_df["amount"].sum()), 2)
        # Deduplicated exposure estimate across direct AP/GL control exceptions
        total_flagged_exposure = round(dup_exposure + sod_exposure + dormant_exposure + gst_exposure + gl_exposure, 2)

        # Cost center risk summary
        cc_spend = scored_ap.groupby("cost_center").agg(
            invoice_count=("invoice_id", "count"),
            total_spend=("amount", "sum"),
            ml_anomalies=("is_ml_anomaly", "sum"),
            avg_risk_score=("ml_risk_score", "mean"),
        ).reset_index()
        cc_summary = [
            {
                "cost_center": r["cost_center"],
                "invoice_count": int(r["invoice_count"]),
                "total_spend": round(float(r["total_spend"]), 2),
                "ml_anomalies": int(r["ml_anomalies"]),
                "avg_risk_score": round(float(r["avg_risk_score"]), 1),
            }
            for r in cc_spend.sort_values("avg_risk_score", ascending=False).to_dict("records")
        ]

        # Monthly spend & anomaly trend
        scored_ap["month"] = scored_ap["invoice_date"].astype(str).str.slice(0, 7)
        monthly = scored_ap.groupby("month").agg(
            spend=("amount", "sum"),
            invoices=("invoice_id", "count"),
            anomalies=("is_ml_anomaly", "sum"),
        ).reset_index().sort_values("month")
        monthly_trend = [
            {
                "month": r["month"],
                "spend": round(float(r["spend"]), 2),
                "invoices": int(r["invoices"]),
                "anomalies": int(r["anomalies"]),
            }
            for r in monthly.to_dict("records")
        ]

        # Vendor risk leaderboard (aggregate anomaly + duplicate + split + dormant signals)
        vendor_risk: dict[str, dict] = {}
        for _, v in vendors_df.iterrows():
            vendor_risk[v["vendor_id"]] = {
                "vendor_id": v["vendor_id"],
                "vendor_name": v["vendor_name"],
                "category": v["category"],
                "status": v["status"],
                "total_spend": 0.0,
                "invoice_count": 0,
                "flags": [],
                "risk_points": 0,
            }
        for r in scored_ap.groupby("vendor_id").agg(spend=("amount", "sum"), cnt=("invoice_id", "count"), anom=("is_ml_anomaly", "sum")).reset_index().to_dict("records"):
            vid = r["vendor_id"]
            if vid in vendor_risk:
                vendor_risk[vid]["total_spend"] = round(float(r["spend"]), 2)
                vendor_risk[vid]["invoice_count"] = int(r["cnt"])
                if r["anom"] > 0:
                    vendor_risk[vid]["flags"].append(f"{int(r['anom'])} ML anomalies")
                    vendor_risk[vid]["risk_points"] += int(r["anom"]) * 15
        for d in duplicates:
            vid = d["vendor_id"]
            if vid in vendor_risk:
                vendor_risk[vid]["flags"].append("Duplicate invoice")
                vendor_risk[vid]["risk_points"] += 30
        for s in split_pos:
            vid = s["vendor_id"]
            if vid in vendor_risk:
                vendor_risk[vid]["flags"].append("Split PO cluster")
                vendor_risk[vid]["risk_points"] += 25
        for sb in compliance["shared_bank_accounts"]:
            for v in sb["vendors"]:
                vid = v["vendor_id"]
                if vid in vendor_risk:
                    vendor_risk[vid]["flags"].append("Shared bank account")
                    vendor_risk[vid]["risk_points"] += 40
        for dp in compliance["dormant_vendor_payments"]:
            vid = dp["vendor_id"]
            if vid in vendor_risk:
                vendor_risk[vid]["flags"].append("Dormant vendor payout")
                vendor_risk[vid]["risk_points"] += 35

        high_risk_vendors = []
        for v in vendor_risk.values():
            if v["risk_points"] > 0:
                v["flags"] = sorted(set(v["flags"]))
                v["risk_score"] = min(100, v["risk_points"])
                high_risk_vendors.append(v)
        high_risk_vendors.sort(key=lambda x: (x["risk_score"], x["total_spend"]), reverse=True)

        top_ml_records = [
            {
                "invoice_id": r["invoice_id"],
                "invoice_number": r["invoice_number"],
                "vendor_id": r["vendor_id"],
                "vendor_name": r.get("vendor_name", r["vendor_id"]),
                "cost_center": r["cost_center"],
                "invoice_date": r["invoice_date"],
                "amount": round(float(r["amount"]), 2),
                "ml_risk_score": float(r["ml_risk_score"]),
                "modified_z": round(float(r["modified_z"]), 2),
                "anomaly_reasons": r["anomaly_reasons"],
            }
            for r in ml_anomalies.head(100).to_dict("records")
        ]

        result = {
            "kpis": {
                "total_ap_invoices": int(len(ap_df)),
                "total_purchase_orders": int(len(pos_df)),
                "total_gl_entries": int(len(gl_df)),
                "total_vendors": int(len(vendors_df)),
                "total_employees": int(len(employees_df)),
                "total_ap_spend": total_ap_spend,
                "total_gl_volume": total_gl_volume,
                "recoverable_duplicate_leakage": dup_exposure,
                "total_flagged_exposure": total_flagged_exposure,
                "total_findings_count": sum(f["affected_count"] for f in findings),
                "ml_anomalies_count": int(len(ml_anomalies)),
                "benford_ap_conformity": benford_ap["conformity"],
                "benford_ap_mad": benford_ap["mad"],
            },
            "findings": findings,
            "benford": {
                "ap_invoices": benford_ap,
                "gl_entries": benford_gl,
            },
            "duplicates": duplicates,
            "split_pos": split_pos,
            "sod_violations": sod_violations,
            "risky_gl": risky_gl,
            "compliance": compliance,
            "ml_anomalies": top_ml_records,
            "ml_top_exposure": ml_top_exposure,
            "cost_center_summary": cc_summary,
            "monthly_trend": monthly_trend,
            "high_risk_vendors": high_risk_vendors[:40],
        }
        self._cache = result
        return result
