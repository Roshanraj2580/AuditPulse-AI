"""Exact and fuzzy near-duplicate AP invoice detector."""

from __future__ import annotations

import re
import pandas as pd
from rapidfuzz import fuzz


def _norm_inv(num: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(num).upper())


def detect_duplicate_invoices(invoices_df: pd.DataFrame) -> list[dict]:
    """Detect exact duplicates and fuzzy near-duplicates within the same vendor."""
    if invoices_df.empty:
        return []

    df = invoices_df.copy()
    df["invoice_dt"] = pd.to_datetime(df["invoice_date"], errors="coerce")
    df["norm_num"] = df["invoice_number"].map(_norm_inv)
    df = df.sort_values(["vendor_id", "amount", "invoice_dt"]).reset_index(drop=True)

    findings: list[dict] = []
    seen_pairs: set[tuple[str, str]] = set()

    # Group by vendor_id for fast pairwise comparison on matching/near-matching amounts
    for vendor_id, grp in df.groupby("vendor_id", sort=False):
        if len(grp) < 2:
            continue
        rows = grp.to_dict("records")
        n = len(rows)
        for i in range(n):
            r1 = rows[i]
            for j in range(i + 1, n):
                r2 = rows[j]
                amt1, amt2 = float(r1["amount"]), float(r2["amount"])
                if amt2 - amt1 > max(1.0, amt1 * 0.01):
                    # Sorted by amount; no more matches possible for r1
                    break

                dt1, dt2 = r1["invoice_dt"], r2["invoice_dt"]
                if pd.isna(dt1) or pd.isna(dt2):
                    continue
                day_gap = abs((dt2 - dt1).days)
                if day_gap > 10:
                    continue

                pair_key = tuple(sorted((r1["invoice_id"], r2["invoice_id"])))
                if pair_key in seen_pairs:
                    continue

                n1, n2 = str(r1["invoice_number"]), str(r2["invoice_number"])
                sim = fuzz.ratio(n1.upper(), n2.upper())
                exact_match = (n1.upper() == n2.upper()) and (abs(amt1 - amt2) < 0.01)
                near_dup = (abs(amt1 - amt2) < 0.01) and (sim >= 76 or _norm_inv(n1).startswith(_norm_inv(n2)) or _norm_inv(n2).startswith(_norm_inv(n1)))

                if exact_match or near_dup:
                    seen_pairs.add(pair_key)
                    findings.append({
                        "duplicate_type": "EXACT" if exact_match else "FUZZY_NEAR_DUPLICATE",
                        "vendor_id": vendor_id,
                        "vendor_name": r1.get("vendor_name", vendor_id),
                        "original_invoice_id": r1["invoice_id"],
                        "original_invoice_number": n1,
                        "original_date": r1["invoice_date"],
                        "duplicate_invoice_id": r2["invoice_id"],
                        "duplicate_invoice_number": n2,
                        "duplicate_date": r2["invoice_date"],
                        "amount": round(amt2, 2),
                        "day_gap": int(day_gap),
                        "similarity_score": round(float(sim), 1),
                        "cost_center": r2.get("cost_center", ""),
                    })

    findings.sort(key=lambda x: x["amount"], reverse=True)
    return findings
