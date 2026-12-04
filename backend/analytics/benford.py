"""Benford's Law first-digit forensic conformance analysis."""

from __future__ import annotations

import math
import numpy as np
import pandas as pd
from scipy.stats import chisquare

BENFORD_EXPECTED = {d: math.log10(1.0 + 1.0 / d) for d in range(1, 10)}


def _leading_digit(val: float) -> int | None:
    if val is None or not np.isfinite(val) or val <= 0:
        return None
    s = f"{abs(float(val)):.6f}".lstrip("0").lstrip(".")
    for ch in s:
        if ch.isdigit() and ch != "0":
            return int(ch)
    return None


def analyze_benford(amounts: pd.Series | list[float], label: str = "AP Invoices") -> dict:
    """Run first-digit Benford's Law test with Chi-square, Z-stats, and Nigrini MAD."""
    series = pd.Series(amounts, dtype="float64").dropna()
    digits = series.map(_leading_digit).dropna().astype(int)
    n = int(len(digits))

    if n < 30:
        return {
            "label": label,
            "sample_size": n,
            "mad": 0.0,
            "chi_square": 0.0,
            "p_value": 1.0,
            "conformity": "Insufficient Sample (<30)",
            "flagged_digits": [],
            "digits": [],
        }

    counts = digits.value_counts().to_dict()
    obs_counts = [int(counts.get(d, 0)) for d in range(1, 10)]
    exp_counts = [BENFORD_EXPECTED[d] * n for d in range(1, 10)]
    chi2_stat, p_val = chisquare(f_obs=obs_counts, f_exp=exp_counts)

    digit_rows = []
    abs_devs = []
    flagged_digits = []
    for d in range(1, 10):
        obs_c = int(counts.get(d, 0))
        obs_p = obs_c / n
        exp_p = BENFORD_EXPECTED[d]
        diff = obs_p - exp_p
        abs_devs.append(abs(diff))
        denom = math.sqrt(exp_p * (1.0 - exp_p) / n)
        # Continuity-corrected Z-statistic
        z_stat = max(0.0, abs(diff) - (1.0 / (2.0 * n))) / denom if denom > 0 else 0.0
        is_flagged = bool(z_stat > 1.96 and obs_p > exp_p)
        if is_flagged:
            flagged_digits.append(d)
        digit_rows.append({
            "digit": d,
            "observed_count": obs_c,
            "observed_pct": round(obs_p * 100, 2),
            "expected_pct": round(exp_p * 100, 2),
            "deviation_pct": round(diff * 100, 2),
            "z_stat": round(z_stat, 2),
            "flagged": is_flagged,
        })

    mad = float(np.mean(abs_devs))
    if mad <= 0.006:
        conformity = "Close Conformity"
    elif mad <= 0.012:
        conformity = "Acceptable Conformity"
    elif mad <= 0.015:
        conformity = "Marginally Acceptable"
    else:
        conformity = "Nonconformity (Audit Review)"

    return {
        "label": label,
        "sample_size": n,
        "mad": round(mad, 5),
        "chi_square": round(float(chi2_stat), 2),
        "p_value": round(float(p_val), 6),
        "conformity": conformity,
        "flagged_digits": flagged_digits,
        "digits": digit_rows,
    }
