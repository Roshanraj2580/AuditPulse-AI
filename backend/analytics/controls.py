"""Internal control testing: Split-PO structuring, SoD conflicts, GL overrides, vendor integrity."""

from __future__ import annotations

from datetime import timedelta
import pandas as pd

from backend.config import L1_APPROVAL_LIMIT, L2_APPROVAL_LIMIT, L3_VP_APPROVAL_LIMIT


def _clean_str(val: object) -> str:
    if val is None or pd.isna(val):
        return ""
    return str(val).strip()


def detect_split_pos(pos_df: pd.DataFrame, vendors_df: pd.DataFrame | None = None) -> list[dict]:
    """Identify clusters of POs to the same vendor within 72h that circumvent approval limits."""
    if pos_df.empty:
        return []

    df = pos_df.copy()
    df["po_dt"] = pd.to_datetime(df["po_date"], errors="coerce")
    df = df.dropna(subset=["po_dt"]).sort_values(["vendor_id", "po_dt"])

    vendor_names = (
        dict(zip(vendors_df["vendor_id"], vendors_df["vendor_name"]))
        if vendors_df is not None and not vendors_df.empty
        else {}
    )

    thresholds = [L1_APPROVAL_LIMIT, L2_APPROVAL_LIMIT, L3_VP_APPROVAL_LIMIT]
    findings: list[dict] = []
    seen_po_sets: set[tuple[str, ...]] = set()

    for (vendor_id, cost_center), grp in df.groupby(["vendor_id", "cost_center"], sort=False):
        if len(grp) < 2:
            continue
        rows = grp.to_dict("records")
        for i in range(len(rows)):
            anchor_dt = rows[i]["po_dt"]
            window_rows = [
                r for r in rows[i:]
                if timedelta(0) <= (r["po_dt"] - anchor_dt) <= timedelta(days=3)
            ]
            if len(window_rows) < 2:
                continue

            amounts = [float(r["po_amount"]) for r in window_rows]
            total_amt = sum(amounts)
            max_single = max(amounts)

            # Check if every single PO sits just under a threshold (e.g. 85%-99.9%) while sum crosses it
            crossed = None
            for thr in thresholds:
                if max_single < thr and total_amt >= thr:
                    near_threshold_count = sum(1 for a in amounts if a >= thr * 0.80)
                    if near_threshold_count >= 2:
                        crossed = thr
                        break

            if crossed is not None:
                po_ids = tuple(sorted(r["po_id"] for r in window_rows))
                if po_ids in seen_po_sets:
                    continue
                seen_po_sets.add(po_ids)
                findings.append({
                    "vendor_id": vendor_id,
                    "vendor_name": vendor_names.get(vendor_id, vendor_id),
                    "cost_center": cost_center,
                    "po_ids": list(po_ids),
                    "po_count": len(window_rows),
                    "window_start": window_rows[0]["po_date"],
                    "window_end": window_rows[-1]["po_date"],
                    "individual_amounts": [round(a, 2) for a in amounts],
                    "combined_amount": round(total_amt, 2),
                    "bypassed_threshold": crossed,
                })

    findings.sort(key=lambda x: x["combined_amount"], reverse=True)
    return findings


def detect_sod_violations(ap_enriched_df: pd.DataFrame, gl_df: pd.DataFrame) -> list[dict]:
    """Detect Segregation of Duties (SoD) conflicts across P2P and GL workflows."""
    violations: list[dict] = []

    if not ap_enriched_df.empty:
        for row in ap_enriched_df.to_dict("records"):
            creator = _clean_str(row.get("created_by"))
            approver = _clean_str(row.get("approved_by"))
            onboarder = _clean_str(row.get("vendor_onboarded_by"))
            po_creator = _clean_str(row.get("po_created_by"))

            conflict_reasons = []
            if creator and approver and creator == approver and approver != "PENDING_REVIEW":
                conflict_reasons.append("Invoice creator also approved payment")
            if onboarder and approver and onboarder == approver:
                conflict_reasons.append("Vendor onboarder also approved vendor invoice")
            if po_creator and approver and po_creator == approver:
                conflict_reasons.append("PO creator also approved invoice")

            if conflict_reasons:
                violations.append({
                    "domain": "Accounts Payable",
                    "record_id": row["invoice_id"],
                    "vendor_id": row.get("vendor_id", ""),
                    "vendor_name": row.get("vendor_name", row.get("vendor_id", "")),
                    "employee_id": approver,
                    "cost_center": row.get("cost_center", ""),
                    "date": row.get("invoice_date", ""),
                    "amount": round(float(row.get("amount", 0.0)), 2),
                    "conflict_type": "; ".join(conflict_reasons),
                })

    if not gl_df.empty:
        manual = gl_df[gl_df["entry_type"] == "MANUAL_ADJUSTMENT"]
        for row in manual.to_dict("records"):
            poster = str(row.get("posted_by") or "")
            approver = str(row.get("approved_by") or "")
            if poster and approver and poster == approver and poster != "SYSTEM_ERP_BATCH":
                violations.append({
                    "domain": "General Ledger",
                    "record_id": row["entry_id"],
                    "vendor_id": "",
                    "vendor_name": row.get("account_name", "GL Manual Entry"),
                    "employee_id": poster,
                    "cost_center": row.get("cost_center", ""),
                    "date": row.get("entry_date", ""),
                    "amount": round(float(row.get("amount", 0.0)), 2),
                    "conflict_type": "Manual journal posted and approved by same employee",
                })

    violations.sort(key=lambda x: x["amount"], reverse=True)
    return violations


def detect_risky_gl_entries(gl_df: pd.DataFrame) -> list[dict]:
    """Flag manual GL entries posted on weekends, off-hours, or large round numbers."""
    if gl_df.empty:
        return []

    manual = gl_df[gl_df["entry_type"] == "MANUAL_ADJUSTMENT"].copy()
    if manual.empty:
        return []

    manual["ts"] = pd.to_datetime(manual["posting_ts"], errors="coerce")
    manual = manual.dropna(subset=["ts"])
    manual["hour"] = manual["ts"].dt.hour
    manual["dow"] = manual["ts"].dt.dayofweek

    risky = []
    for row in manual.to_dict("records"):
        amt = float(row["amount"])
        hr = int(row["hour"])
        dow = int(row["dow"])
        reasons = []
        if dow >= 5:
            reasons.append("Weekend posting")
        if hr < 7 or hr >= 21:
            reasons.append(f"Off-hours posting ({hr:02d}:00 IST)")
        if amt >= 100000 and amt % 50000 == 0:
            reasons.append("Large round-sum manual entry")
        if row.get("posted_by") == row.get("approved_by"):
            reasons.append("Self-approved manual journal")

        # Require either timing override or self-approval (avoid flagging normal daytime round accruals alone unless >= 2 signals)
        if ("Weekend posting" in reasons) or any(r.startswith("Off-hours") for r in reasons) or ("Self-approved manual journal" in reasons):
            risky.append({
                "entry_id": row["entry_id"],
                "entry_date": row["entry_date"],
                "posting_ts": row["posting_ts"],
                "account_code": row["account_code"],
                "account_name": row["account_name"],
                "cost_center": row["cost_center"],
                "amount": round(amt, 2),
                "posted_by": row["posted_by"],
                "approved_by": row["approved_by"],
                "narration": row["narration"],
                "risk_signals": reasons,
            })

    risky.sort(key=lambda x: (len(x["risk_signals"]), x["amount"]), reverse=True)
    return risky


def detect_vendor_and_compliance_issues(ap_enriched_df: pd.DataFrame, vendors_df: pd.DataFrame) -> dict:
    """Check shared vendor bank accounts, dormant vendor payments, non-PO >50k, and GSTIN mismatches."""
    shared_banks = []
    if not vendors_df.empty:
        bank_groups = vendors_df.groupby("bank_account_hash")
        for b_hash, grp in bank_groups:
            if len(grp) > 1:
                shared_banks.append({
                    "bank_account_hash": b_hash,
                    "vendor_count": int(len(grp)),
                    "vendors": [
                        {"vendor_id": r["vendor_id"], "vendor_name": r["vendor_name"], "status": r["status"]}
                        for r in grp.to_dict("records")
                    ],
                })

    dormant_payments = []
    non_po_high_value = []
    gst_mismatches = []

    if not ap_enriched_df.empty:
        for row in ap_enriched_df.to_dict("records"):
            amt = float(row.get("amount", 0.0))
            po_id = _clean_str(row.get("po_id"))
            v_status = _clean_str(row.get("vendor_status"))
            inv_gst = _clean_str(row.get("gstin_on_invoice"))
            mst_gst = _clean_str(row.get("vendor_master_gstin"))

            if v_status == "DORMANT":
                dormant_payments.append({
                    "invoice_id": row["invoice_id"],
                    "vendor_id": row["vendor_id"],
                    "vendor_name": row.get("vendor_name", row["vendor_id"]),
                    "invoice_date": row["invoice_date"],
                    "amount": round(amt, 2),
                    "cost_center": row.get("cost_center", ""),
                })

            if (not po_id) and amt > L1_APPROVAL_LIMIT:
                non_po_high_value.append({
                    "invoice_id": row["invoice_id"],
                    "invoice_number": row["invoice_number"],
                    "vendor_id": row["vendor_id"],
                    "vendor_name": row.get("vendor_name", row["vendor_id"]),
                    "invoice_date": row["invoice_date"],
                    "amount": round(amt, 2),
                    "cost_center": row.get("cost_center", ""),
                })

            if inv_gst and mst_gst and inv_gst != mst_gst:
                gst_mismatches.append({
                    "invoice_id": row["invoice_id"],
                    "vendor_id": row["vendor_id"],
                    "vendor_name": row.get("vendor_name", row["vendor_id"]),
                    "invoice_gstin": inv_gst,
                    "master_gstin": mst_gst,
                    "amount": round(amt, 2),
                    "tax_amount": round(float(row.get("tax_amount", 0.0)), 2),
                })

    return {
        "shared_bank_accounts": shared_banks,
        "dormant_vendor_payments": sorted(dormant_payments, key=lambda x: x["amount"], reverse=True),
        "non_po_high_value": sorted(non_po_high_value, key=lambda x: x["amount"], reverse=True),
        "gst_mismatches": sorted(gst_mismatches, key=lambda x: x["amount"], reverse=True),
    }
