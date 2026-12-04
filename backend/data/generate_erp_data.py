"""Deterministic synthetic ERP dataset generator for Finance & Internal Audit."""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

from backend.config import GENERATED_DIR

COST_CENTERS = [
    "IT & Cloud",
    "Operations & Logistics",
    "Sales & Marketing",
    "Finance & Treasury",
    "Facilities & Admin",
    "R&D Engineering",
    "HR & People",
]

VENDOR_CATEGORIES = [
    "Cloud & Software",
    "Professional Advisory",
    "Logistics & Freight",
    "Office Supplies",
    "Marketing Agency",
    "Facility Maintenance",
    "IT Hardware",
]

GL_ACCOUNTS = [
    ("5100", "Software & SaaS Subscriptions"),
    ("5210", "Legal & Advisory Fees"),
    ("5300", "Freight & Distribution Expense"),
    ("5420", "Marketing & Promotions"),
    ("5510", "Travel & Entertainment"),
    ("5600", "Facility Lease & Utilities"),
    ("5720", "IT Infrastructure & Hardware"),
    ("2100", "Accounts Payable Control"),
    ("1200", "Input Tax Credit (GST)"),
]

VENDOR_PREFIXES = [
    "Apex", "Meridian", "Vertex", "Horizon", "Kestrel", "Prism", "Vanguard",
    "Nimbus", "Cobalt", "Aurelia", "Strata", "Solstice", "Vector", "Zenith",
    "Keystone", "Crestline", "Atlas", "Trident", "Pinnacle", "Harbor",
    "Sapphire", "Catalyst", "Beacon", "Monarch", "Silverline", "Bridgewater",
    "Northstar", "Oakridge", "Quantum", "Synergy",
]
VENDOR_SUFFIXES = [
    "Solutions Pvt Ltd", "Systems India", "Advisory LLP", "Technologies",
    "Logistics Pvt Ltd", "Services", "Enterprises", "Consulting",
]

STATE_CODES = ["27", "29", "07", "33", "19", "24", "36", "06"]


def _make_gstin(rng: random.Random, state_code: str | None = None) -> str:
    sc = state_code or rng.choice(STATE_CODES)
    letters = "".join(rng.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=5))
    digits = "".join(rng.choices("0123456789", k=4))
    tail = rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    return f"{sc}{letters}{digits}{tail}1Z{rng.choice('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ')}"


def _hash_bank(seed_str: str) -> str:
    return "BNK-" + hashlib.sha256(seed_str.encode()).hexdigest()[:12].upper()


def _lognormal_benford_amount(np_rng: np.random.Generator, low: float = 2500.0, high: float = 420000.0) -> float:
    """Draw realistic invoice/PO amounts that naturally follow Benford's Law."""
    val = float(np.exp(np_rng.uniform(np.log(low), np.log(high))))
    return round(val, 2)


def generate_erp_dataset(output_dir: Path | None = None, seed: int = 42) -> dict[str, Path]:
    out = output_dir or GENERATED_DIR
    out.mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    start_date = datetime(2026, 1, 1)
    end_date = datetime(2026, 11, 30)
    total_days = (end_date - start_date).days

    # 1. Employees (60)
    roles = ["Analyst", "Senior Analyst", "Manager", "Cost Center Head", "Director", "VP Finance", "AP Clerk", "Controller"]
    employees = []
    for i in range(1, 61):
        dept = COST_CENTERS[i % len(COST_CENTERS)]
        role = roles[i % len(roles)]
        employees.append({
            "employee_id": f"EMP-{1000 + i}",
            "name": f"Employee_{i:02d}",
            "department": dept,
            "role": role,
            "approval_limit": (
                500000.0 if role in ("Director", "VP Finance", "Controller")
                else 100000.0 if role == "Cost Center Head"
                else 50000.0 if role == "Manager"
                else 0.0
            ),
        })
    employees_df = pd.DataFrame(employees)
    approver_ids = [e["employee_id"] for e in employees if e["approval_limit"] >= 50000.0]
    senior_approver_ids = [e["employee_id"] for e in employees if e["approval_limit"] >= 100000.0]
    clerk_ids = [e["employee_id"] for e in employees if e["approval_limit"] == 0.0]

    # 2. Vendors (140)
    vendors = []
    used_names = set()
    for i in range(1, 141):
        while True:
            name = f"{rng.choice(VENDOR_PREFIXES)} {rng.choice(VENDOR_SUFFIXES)}"
            if name not in used_names:
                used_names.add(name)
                break
        is_dormant = i in (12, 37, 88, 119)
        vendors.append({
            "vendor_id": f"VND-{2000 + i}",
            "vendor_name": name,
            "category": VENDOR_CATEGORIES[i % len(VENDOR_CATEGORIES)],
            "gstin": _make_gstin(rng),
            "bank_account_hash": _hash_bank(f"vendor-bank-{i}"),
            "status": "DORMANT" if is_dormant else "ACTIVE",
            "onboarded_by": rng.choice(clerk_ids),
            "onboarded_date": (start_date - timedelta(days=rng.randint(30, 400))).strftime("%Y-%m-%d"),
            "payment_terms_days": rng.choice([15, 30, 45, 60]),
        })

    # Inject shared bank account collusion pairs (3 pairs)
    vendors[14]["bank_account_hash"] = vendors[5]["bank_account_hash"]
    vendors[62]["bank_account_hash"] = vendors[28]["bank_account_hash"]
    vendors[103]["bank_account_hash"] = vendors[71]["bank_account_hash"]
    vendors_df = pd.DataFrame(vendors)
    active_vendors = [v for v in vendors if v["status"] == "ACTIVE"]

    # Ground-truth audit labels for testing/validation (never exposed to detectors)
    ground_truth: list[dict] = []

    # 3. Purchase Orders (~2,200 normal + 16 split-PO clusters)
    pos = []
    po_counter = 1
    for _ in range(2200):
        v = rng.choice(active_vendors)
        cc = rng.choice(COST_CENTERS)
        amt = _lognormal_benford_amount(np_rng, 4000.0, 450000.0)
        dt = start_date + timedelta(days=rng.randint(0, total_days))
        # Ensure weekday for normal POs
        while dt.weekday() >= 5:
            dt += timedelta(days=1)
        creator = rng.choice(clerk_ids)
        approver = rng.choice(senior_approver_ids if amt > 50000 else approver_ids)
        pos.append({
            "po_id": f"PO-2026-{po_counter:05d}",
            "vendor_id": v["vendor_id"],
            "cost_center": cc,
            "category": v["category"],
            "po_date": dt.strftime("%Y-%m-%d"),
            "po_amount": amt,
            "created_by": creator,
            "approved_by": approver,
        })
        po_counter += 1

    # Inject 16 split-PO structuring clusters (2-3 POs on same/next day just under 100k or 50k)
    for c_idx in range(16):
        v = active_vendors[(c_idx * 7) % len(active_vendors)]
        cc = COST_CENTERS[c_idx % len(COST_CENTERS)]
        base_dt = start_date + timedelta(days=20 + c_idx * 18)
        while base_dt.weekday() >= 5:
            base_dt += timedelta(days=1)
        threshold = 100000.0 if c_idx % 2 == 0 else 50000.0
        n_splits = 3 if c_idx % 3 == 0 else 2
        creator = rng.choice(clerk_ids)
        approver = rng.choice(approver_ids)
        split_ids = []
        for s in range(n_splits):
            amt = round(rng.uniform(threshold * 0.91, threshold * 0.985), 2)
            p_id = f"PO-2026-{po_counter:05d}"
            split_ids.append(p_id)
            pos.append({
                "po_id": p_id,
                "vendor_id": v["vendor_id"],
                "cost_center": cc,
                "category": v["category"],
                "po_date": (base_dt + timedelta(days=s % 2)).strftime("%Y-%m-%d"),
                "po_amount": amt,
                "created_by": creator,
                "approved_by": approver,
            })
            po_counter += 1
        ground_truth.append({
            "anomaly_type": "SPLIT_PO",
            "entity_id": ",".join(split_ids),
            "vendor_id": v["vendor_id"],
        })

    pos_df = pd.DataFrame(pos)

    # 4. AP Invoices (~4,600 normal + injected duplicates, SoD, PO-bypass, GST mismatch, dormant payments, extreme outliers)
    invoices = []
    inv_counter = 1
    po_lookup = pos_df.to_dict("records")

    for i in range(4600):
        use_po = rng.random() < 0.72
        if use_po:
            po = po_lookup[i % len(po_lookup)]
            v = next(x for x in vendors if x["vendor_id"] == po["vendor_id"])
            po_id = po["po_id"]
            cc = po["cost_center"]
            cat = po["category"]
            base_dt = datetime.strptime(po["po_date"], "%Y-%m-%d") + timedelta(days=rng.randint(2, 20))
            amt = round(po["po_amount"] * rng.uniform(0.95, 1.02), 2)
        else:
            v = rng.choice(active_vendors)
            po_id = ""
            cc = rng.choice(COST_CENTERS)
            cat = v["category"]
            base_dt = start_date + timedelta(days=rng.randint(0, total_days))
            amt = _lognormal_benford_amount(np_rng, 1800.0, 42000.0)

        while base_dt.weekday() >= 5:
            base_dt += timedelta(days=1)
        post_dt = base_dt + timedelta(hours=rng.randint(9, 18), minutes=rng.randint(0, 59))
        creator = rng.choice(clerk_ids)
        approver = rng.choice(senior_approver_ids if amt > 50000 else approver_ids)
        tax_amt = round(amt * 0.18, 2)

        inv_id = f"AP-{inv_counter:06d}"
        inv_num = f"INV-{v['vendor_id'][-3:]}-{10000 + inv_counter}"
        invoices.append({
            "invoice_id": inv_id,
            "invoice_number": inv_num,
            "vendor_id": v["vendor_id"],
            "po_id": po_id,
            "cost_center": cc,
            "category": cat,
            "invoice_date": base_dt.strftime("%Y-%m-%d"),
            "posting_ts": post_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "amount": amt,
            "tax_amount": tax_amt,
            "gstin_on_invoice": v["gstin"],
            "created_by": creator,
            "approved_by": approver,
            "payment_status": rng.choice(["PAID", "PAID", "PAID", "APPROVED"]),
        })
        inv_counter += 1

    # Inject 14 exact duplicate invoices & 14 near-duplicate fuzzy invoices
    for idx in range(28):
        src = dict(invoices[100 + idx * 95])
        inv_id = f"AP-{inv_counter:06d}"
        src["invoice_id"] = inv_id
        orig_dt = datetime.strptime(src["invoice_date"], "%Y-%m-%d")
        new_dt = orig_dt + timedelta(days=rng.randint(1, 5))
        src["invoice_date"] = new_dt.strftime("%Y-%m-%d")
        src["posting_ts"] = (new_dt + timedelta(hours=11, minutes=20)).strftime("%Y-%m-%d %H:%M:%S")
        if idx < 14:
            # Exact invoice number + vendor + amount duplicate
            pass
        else:
            # Near-duplicate suffix / slash variant
            suffix = rng.choice(["-A", "/REV", "R", "-1"])
            src["invoice_number"] = f"{src['invoice_number']}{suffix}"
        invoices.append(src)
        ground_truth.append({
            "anomaly_type": "DUPLICATE_INVOICE",
            "entity_id": inv_id,
            "vendor_id": src["vendor_id"],
        })
        inv_counter += 1

    # Inject 18 SoD violations (same employee created vendor OR PO and approved invoice, or created & approved invoice)
    for idx in range(18):
        v = active_vendors[(idx * 5) % len(active_vendors)]
        dt = start_date + timedelta(days=30 + idx * 14)
        amt = round(rng.uniform(45000.0, 240000.0), 2)
        same_emp = v["onboarded_by"] if idx % 2 == 0 else rng.choice(approver_ids)
        inv_id = f"AP-{inv_counter:06d}"
        invoices.append({
            "invoice_id": inv_id,
            "invoice_number": f"INV-SOD-{inv_counter}",
            "vendor_id": v["vendor_id"],
            "po_id": "",
            "cost_center": COST_CENTERS[idx % len(COST_CENTERS)],
            "category": v["category"],
            "invoice_date": dt.strftime("%Y-%m-%d"),
            "posting_ts": (dt + timedelta(hours=14)).strftime("%Y-%m-%d %H:%M:%S"),
            "amount": amt,
            "tax_amount": round(amt * 0.18, 2),
            "gstin_on_invoice": v["gstin"],
            "created_by": same_emp,
            "approved_by": same_emp,
            "payment_status": "PAID",
        })
        ground_truth.append({
            "anomaly_type": "SOD_VIOLATION",
            "entity_id": inv_id,
            "vendor_id": v["vendor_id"],
        })
        inv_counter += 1

    # Inject 15 high-value non-PO invoices (>50k) & 10 GSTIN mismatches & 6 dormant vendor payments
    for idx in range(15):
        v = active_vendors[(idx * 8) % len(active_vendors)]
        dt = start_date + timedelta(days=15 + idx * 17)
        amt = round(rng.uniform(85000.0, 390000.0), 2)
        inv_id = f"AP-{inv_counter:06d}"
        invoices.append({
            "invoice_id": inv_id,
            "invoice_number": f"INV-NOPO-{inv_counter}",
            "vendor_id": v["vendor_id"],
            "po_id": "",
            "cost_center": COST_CENTERS[idx % len(COST_CENTERS)],
            "category": "Professional Advisory",
            "invoice_date": dt.strftime("%Y-%m-%d"),
            "posting_ts": (dt + timedelta(hours=15)).strftime("%Y-%m-%d %H:%M:%S"),
            "amount": amt,
            "tax_amount": round(amt * 0.18, 2),
            "gstin_on_invoice": _make_gstin(rng) if idx < 10 else v["gstin"],
            "created_by": rng.choice(clerk_ids),
            "approved_by": rng.choice(senior_approver_ids),
            "payment_status": "PAID",
        })
        ground_truth.append({
            "anomaly_type": "NON_PO_OR_GST_BREACH",
            "entity_id": inv_id,
            "vendor_id": v["vendor_id"],
        })
        inv_counter += 1

    dormant_vendors = [v for v in vendors if v["status"] == "DORMANT"]
    for idx, dv in enumerate(dormant_vendors * 2):
        dt = start_date + timedelta(days=200 + idx * 11)
        amt = round(rng.uniform(62000.0, 295000.0), 2)
        inv_id = f"AP-{inv_counter:06d}"
        invoices.append({
            "invoice_id": inv_id,
            "invoice_number": f"INV-DORM-{inv_counter}",
            "vendor_id": dv["vendor_id"],
            "po_id": "",
            "cost_center": "Facilities & Admin",
            "category": dv["category"],
            "invoice_date": dt.strftime("%Y-%m-%d"),
            "posting_ts": (dt + timedelta(hours=16)).strftime("%Y-%m-%d %H:%M:%S"),
            "amount": amt,
            "tax_amount": round(amt * 0.18, 2),
            "gstin_on_invoice": dv["gstin"],
            "created_by": rng.choice(clerk_ids),
            "approved_by": rng.choice(approver_ids),
            "payment_status": "PAID",
        })
        ground_truth.append({
            "anomaly_type": "DORMANT_VENDOR_PAYMENT",
            "entity_id": inv_id,
            "vendor_id": dv["vendor_id"],
        })
        inv_counter += 1

    # Inject 8 extreme statistical outliers (e.g., 14L - 32L INR spikes)
    for idx in range(8):
        v = active_vendors[(idx * 13) % len(active_vendors)]
        dt = start_date + timedelta(days=45 + idx * 30)
        amt = round(rng.uniform(1450000.0, 3250000.0), 2)
        inv_id = f"AP-{inv_counter:06d}"
        invoices.append({
            "invoice_id": inv_id,
            "invoice_number": f"INV-OUT-{inv_counter}",
            "vendor_id": v["vendor_id"],
            "po_id": "",
            "cost_center": "Office Supplies" if idx % 2 == 0 else "Facilities & Admin",
            "category": "Office Supplies",
            "invoice_date": dt.strftime("%Y-%m-%d"),
            "posting_ts": (dt + timedelta(hours=23, minutes=15)).strftime("%Y-%m-%d %H:%M:%S"),
            "amount": amt,
            "tax_amount": round(amt * 0.18, 2),
            "gstin_on_invoice": v["gstin"],
            "created_by": rng.choice(clerk_ids),
            "approved_by": rng.choice(senior_approver_ids),
            "payment_status": "PAID",
        })
        ground_truth.append({
            "anomaly_type": "STATISTICAL_OUTLIER",
            "entity_id": inv_id,
            "vendor_id": v["vendor_id"],
        })
        inv_counter += 1

    # Inject subtle Benford digit-9 / digit-4 clustering in 280 invoices just below 50k/100k
    for idx in range(280):
        v = active_vendors[(idx * 3) % len(active_vendors)]
        dt = start_date + timedelta(days=rng.randint(0, total_days))
        while dt.weekday() >= 5:
            dt += timedelta(days=1)
        amt = round(rng.uniform(95200.0, 99850.0) if idx % 2 == 0 else rng.uniform(47500.0, 49900.0), 2)
        inv_id = f"AP-{inv_counter:06d}"
        invoices.append({
            "invoice_id": inv_id,
            "invoice_number": f"INV-TH-{inv_counter}",
            "vendor_id": v["vendor_id"],
            "po_id": "",
            "cost_center": COST_CENTERS[idx % len(COST_CENTERS)],
            "category": v["category"],
            "invoice_date": dt.strftime("%Y-%m-%d"),
            "posting_ts": (dt + timedelta(hours=13)).strftime("%Y-%m-%d %H:%M:%S"),
            "amount": amt,
            "tax_amount": round(amt * 0.18, 2),
            "gstin_on_invoice": v["gstin"],
            "created_by": rng.choice(clerk_ids),
            "approved_by": rng.choice(approver_ids),
            "payment_status": "PAID",
        })
        inv_counter += 1

    invoices_df = pd.DataFrame(invoices)

    # 5. General Ledger Journal Entries (~5,500 normal + 32 off-hours/weekend/round/SoD manual entries)
    gl_entries = []
    gl_counter = 1
    for i in range(5500):
        acct_code, acct_name = GL_ACCOUNTS[i % 7]
        dt = start_date + timedelta(days=rng.randint(0, total_days))
        while dt.weekday() >= 5:
            dt += timedelta(days=1)
        post_ts = dt + timedelta(hours=rng.randint(9, 19), minutes=rng.randint(0, 59))
        amt = _lognormal_benford_amount(np_rng, 3000.0, 350000.0)
        is_manual = rng.random() < 0.08
        posted_by = rng.choice(clerk_ids) if is_manual else "SYSTEM_ERP_BATCH"
        approved_by = rng.choice(senior_approver_ids) if is_manual else "SYSTEM_AUTO"
        gl_entries.append({
            "entry_id": f"GL-{gl_counter:06d}",
            "entry_date": dt.strftime("%Y-%m-%d"),
            "posting_ts": post_ts.strftime("%Y-%m-%d %H:%M:%S"),
            "account_code": acct_code,
            "account_name": acct_name,
            "cost_center": rng.choice(COST_CENTERS),
            "entry_type": "MANUAL_ADJUSTMENT" if is_manual else "AUTO_SUBLEDGER",
            "amount": amt,
            "posted_by": posted_by,
            "approved_by": approved_by,
            "narration": "Month-end accrual reclassification" if is_manual else "Automated AP sub-ledger posting",
        })
        gl_counter += 1

    # Inject 32 high-risk manual GL entries (weekend / late-night / round-amount / self-approved)
    for idx in range(32):
        dt = start_date + timedelta(days=6 + idx * 9)
        if idx % 2 == 0:
            # Force Sunday
            while dt.weekday() != 6:
                dt += timedelta(days=1)
            hour = rng.randint(10, 21)
        else:
            # Late night 23:00 - 03:00
            hour = rng.choice([23, 0, 1, 2, 3])
        post_ts = dt + timedelta(hours=hour, minutes=rng.randint(5, 55))
        amt = float(rng.choice([150000, 250000, 400000, 500000, 750000, 1000000]))
        acct_code, acct_name = GL_ACCOUNTS[idx % 5]
        poster = rng.choice(senior_approver_ids)
        approver = poster if idx % 3 == 0 else rng.choice(approver_ids)
        entry_id = f"GL-{gl_counter:06d}"
        gl_entries.append({
            "entry_id": entry_id,
            "entry_date": dt.strftime("%Y-%m-%d"),
            "posting_ts": post_ts.strftime("%Y-%m-%d %H:%M:%S"),
            "account_code": acct_code,
            "account_name": acct_name,
            "cost_center": COST_CENTERS[idx % len(COST_CENTERS)],
            "entry_type": "MANUAL_ADJUSTMENT",
            "amount": amt,
            "posted_by": poster,
            "approved_by": approver,
            "narration": rng.choice([
                "Urgent quarter-end management adjustment",
                "Manual expense reallocation per directive",
                "Ad-hoc accrual reversal",
                "Vendor settlement override",
            ]),
        })
        ground_truth.append({
            "anomaly_type": "RISKY_MANUAL_GL",
            "entity_id": entry_id,
            "vendor_id": "",
        })
        gl_counter += 1

    gl_df = pd.DataFrame(gl_entries)
    gt_df = pd.DataFrame(ground_truth)

    paths = {
        "employees": out / "employees.csv",
        "vendors": out / "vendors.csv",
        "purchase_orders": out / "purchase_orders.csv",
        "ap_invoices": out / "ap_invoices.csv",
        "gl_journal_entries": out / "gl_journal_entries.csv",
        "ground_truth": out / "audit_ground_truth.csv",
    }
    employees_df.to_csv(paths["employees"], index=False)
    vendors_df.to_csv(paths["vendors"], index=False)
    pos_df.to_csv(paths["purchase_orders"], index=False)
    invoices_df.to_csv(paths["ap_invoices"], index=False)
    gl_df.to_csv(paths["gl_journal_entries"], index=False)
    gt_df.to_csv(paths["ground_truth"], index=False)

    return paths
