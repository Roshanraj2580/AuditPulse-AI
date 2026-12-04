"""Unsupervised ML anomaly detection (Isolation Forest + Robust Modified Z-Score)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler


def score_ap_anomalies(ap_enriched_df: pd.DataFrame) -> pd.DataFrame:
    """Compute multivariate ML anomaly scores and explainable reason codes for AP invoices."""
    if ap_enriched_df.empty:
        return ap_enriched_df.copy()

    df = ap_enriched_df.copy()
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["ts"] = pd.to_datetime(df["posting_ts"], errors="coerce")
    df["posting_hour"] = df["ts"].dt.hour.fillna(12).astype(float)
    df["is_weekend"] = (df["ts"].dt.dayofweek.fillna(0) >= 5).astype(float)
    df["is_off_hours"] = ((df["posting_hour"] < 7) | (df["posting_hour"] >= 21)).astype(float)
    df["log_amount"] = np.log1p(np.maximum(df["amount"], 0.0))

    # Cost-center robust Modified Z-Score using median & MAD
    cc_median = df.groupby("cost_center")["amount"].transform("median")
    abs_dev = (df["amount"] - cc_median).abs()
    cc_mad = abs_dev.groupby(df["cost_center"]).transform("median").replace(0, np.nan).fillna(df["amount"].std() or 1.0)
    df["modified_z"] = 0.6745 * (df["amount"] - cc_median) / cc_mad

    vendor_med = df.groupby("vendor_id")["amount"].transform("median").replace(0, 1.0)
    df["vendor_amt_ratio"] = (df["amount"] / vendor_med).clip(0, 50)
    df["missing_po_high"] = ((df["po_id"].fillna("").astype(str).str.strip() == "") & (df["amount"] > 50000)).astype(float)
    df["is_round_10k"] = ((df["amount"] >= 50000) & (df["amount"] % 10000 == 0)).astype(float)

    feat_cols = [
        "log_amount",
        "modified_z",
        "vendor_amt_ratio",
        "posting_hour",
        "is_weekend",
        "is_off_hours",
        "missing_po_high",
        "is_round_10k",
    ]
    X = df[feat_cols].fillna(0.0).to_numpy()
    X_scaled = RobustScaler().fit_transform(X)

    iso = IsolationForest(n_estimators=150, contamination=0.025, random_state=42)
    preds = iso.fit_predict(X_scaled)
    # decision_function: lower = more anomalous
    raw_dec = -iso.decision_function(X_scaled)
    min_d, max_d = float(raw_dec.min()), float(raw_dec.max())
    norm_iso = (raw_dec - min_d) / (max_d - min_d + 1e-9)

    # Combine Isolation Forest score + Modified Z magnitude into 0..100 risk score
    z_boost = np.clip(np.abs(df["modified_z"]) / 10.0, 0.0, 0.35)
    df["ml_risk_score"] = np.round(np.clip((norm_iso * 75.0) + (z_boost * 70.0), 0.0, 100.0), 1)
    df["is_ml_anomaly"] = (preds == -1) | (df["modified_z"] > 4.5)

    reasons_list = []
    for row in df.to_dict("records"):
        r = []
        if row["modified_z"] > 3.5:
            r.append(f"Cost-center spend spike (Modified Z={row['modified_z']:.1f})")
        if row["vendor_amt_ratio"] > 3.0:
            r.append(f"{row['vendor_amt_ratio']:.1f}x vendor median invoice")
        if row["is_off_hours"] > 0:
            r.append(f"Off-hours posting ({int(row['posting_hour']):02d}:00)")
        if row["is_weekend"] > 0:
            r.append("Weekend posting")
        if row["missing_po_high"] > 0:
            r.append("No PO on >INR 50k invoice")
        if row["is_round_10k"] > 0:
            r.append("Exact round-10k amount")
        if not r and row["is_ml_anomaly"]:
            r.append("Multivariate Isolation Forest outlier")
        reasons_list.append("; ".join(r) if r else "Normal")

    df["anomaly_reasons"] = reasons_list
    return df
