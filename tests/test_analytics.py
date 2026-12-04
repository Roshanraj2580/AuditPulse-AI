"""Unit and recall tests for forensic analytics and ML anomaly detection."""

from pathlib import Path
import pandas as pd

from backend.analytics.benford import analyze_benford
from backend.analytics.engine import AuditEngine
from backend.data.db import ensure_database, run_readonly_sql


def test_database_and_sql_guardrails(tmp_path: Path):
    db_file = tmp_path / "test_audit.duckdb"
    ensure_database(db_file, force_rebuild=True)

    df = run_readonly_sql("SELECT COUNT(*) AS cnt FROM ap_invoices", db_path=db_file)
    assert int(df.iloc[0]["cnt"]) >= 4900

    for bad_sql in ["DROP TABLE ap_invoices", "DELETE FROM vendors", "INSERT INTO vendors VALUES ('x')"]:
        try:
            run_readonly_sql(bad_sql, db_path=db_file)
            assert False, f"Expected ValueError for {bad_sql}"
        except ValueError:
            pass


def test_audit_engine_detects_injected_anomalies(tmp_path: Path):
    db_file = tmp_path / "test_audit.duckdb"
    ensure_database(db_file, force_rebuild=True)

    engine = AuditEngine(db_path=db_file)
    audit = engine.run_full_audit(force_refresh=True)

    gt = pd.read_csv(tmp_path / "audit_ground_truth.csv")
    gt_dups = set(gt[gt["anomaly_type"] == "DUPLICATE_INVOICE"]["entity_id"])
    detected_dups = {d["duplicate_invoice_id"] for d in audit["duplicates"]} | {
        d["original_invoice_id"] for d in audit["duplicates"]
    }
    assert len(gt_dups & detected_dups) >= 24

    gt_sod = set(gt[gt["anomaly_type"] == "SOD_VIOLATION"]["entity_id"])
    detected_sod = {s["record_id"] for s in audit["sod_violations"]}
    assert gt_sod.issubset(detected_sod)

    gt_gl = set(gt[gt["anomaly_type"] == "RISKY_MANUAL_GL"]["entity_id"])
    detected_gl = {g["entry_id"] for g in audit["risky_gl"]}
    assert gt_gl.issubset(detected_gl)

    assert len(audit["split_pos"]) >= 12
    assert len(audit["compliance"]["shared_bank_accounts"]) >= 3
    assert len(audit["compliance"]["dormant_vendor_payments"]) >= 6
    assert len(audit["compliance"]["non_po_high_value"]) >= 15
    assert len(audit["compliance"]["gst_mismatches"]) >= 10
    assert len(audit["ml_anomalies"]) >= 50
    assert len(audit["findings"]) == 6


def test_benford_analysis():
    import numpy as np

    rng = np.random.default_rng(7)
    clean = np.exp(rng.uniform(np.log(100), np.log(100000), size=2000))
    res = analyze_benford(clean, label="Clean")
    assert res["sample_size"] == 2000
    assert res["mad"] < 0.015

    skewed = np.array([98500.0] * 400 + [49000.0] * 300 + [12000.0] * 100)
    res_bad = analyze_benford(skewed, label="Skewed")
    assert res_bad["mad"] > 0.015
    assert 9 in res_bad["flagged_digits"]
