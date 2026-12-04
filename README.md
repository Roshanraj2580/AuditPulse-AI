# AuditPulse AI: Financial Forensics, Internal Audit & Advisory Platform

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-OLAP%20SQL-FFF000?style=flat&logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-Isolation%20Forest-F7931E?style=flat&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![React](https://img.shields.io/badge/React-Vite%20%2B%20Tailwind-61DAFB?style=flat&logo=react&logoColor=black)](https://react.dev/)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-Render-46E3B7?style=flat&logo=render&logoColor=black)](https://auditpulse-ai.onrender.com)

**Live Demo:** https://auditpulse-ai.onrender.com *(Note: Render free-tier instances sleep after inactivity and take ~30–50s on first cold request.)*

AuditPulse AI is a continuous internal audit and financial forensics platform built around Procure-to-Pay (P2P) and General Ledger (GL) workflows. It ingests multi-table ERP records into DuckDB, runs statistical and ML anomaly checks alongside deterministic internal-control rules, pairs them with BM25 policy retrieval over internal audit SOPs, and serves an interactive React dashboard plus an agentic Audit Copilot and ReportLab PDF briefing generator.

---

## Architecture

```mermaid
flowchart TD
    subgraph Data["1. ERP Data & DuckDB Store"]
        ERP["Synthetic ERP Tables\n(AP Invoices, POs, GL Journals,\nVendors, Employees)"]
        DB[("DuckDB\n(auditpulse.duckdb + v_ap_enriched)")]
        ERP --> DB
    end

    subgraph Forensics["2. Forensic Analytics & ML Engine"]
        BEN["Benford's Law\n(Chi-square, Z-stat, Nigrini MAD)"]
        DUP["Duplicate Invoice Detector\n(Exact + RapidFuzz Near-Duplicates)"]
        CTL["Control Tests\n(Split-PO Structuring, SoD,\nOff-Hours GL, Bank Collusion, GSTIN)"]
        ISO["Isolation Forest + Modified Z-Score\n(Multivariate Risk Scoring)"]
        DB --> BEN
        DB --> DUP
        DB --> CTL
        DB --> ISO
    end

    subgraph Agent["3. Policy RAG & Agentic Copilot"]
        SOP["Internal Audit SOPs\n(POL-PROC-2026, SOP-AP-04, ICFR-GL-09)"]
        RAG["BM25 Policy Retriever"]
        COP["AuditCopilot\n(Gemini Function Calling + Local Fallback)"]
        SOP --> RAG
        RAG --> COP
        DB --> COP
        Forensics --> COP
    end

    subgraph Delivery["4. API, Reporting & React UI"]
        API["FastAPI REST API\n(+ CSV Upload & Read-Only SQL)"]
        PDF["ReportLab Executive PDF\n& CSV Export"]
        UI["React + Tailwind + Recharts\n(5-Tab Audit Workbench)"]
        Forensics --> API
        COP --> API
        API --> PDF
        API --> UI
    end
```

---

## What It Catches (Verified Baseline Run)

Across a deterministic FY26 ERP dataset of **4,957 AP invoices** (INR 375.68M), **2,238 purchase orders**, **5,532 GL journal entries** (INR 407.44M), **140 vendors**, and **60 employees**, the engine flags **320 control exceptions** across 6 structured **5-Cs** audit findings (Condition, Criteria, Cause, Effect, Recommendation):

| ID | Finding | Severity | Exceptions | Exposure (INR) |
| --- | --- | --- | ---: | ---: |
| `AUD-01` | Exact & Near-Duplicate AP Invoice Payments | Critical | 28 | 2,653,240 |
| `AUD-02` | Purchase Order Splitting to Bypass Approval Limits | High | 22 | 3,522,270 |
| `AUD-03` | Segregation of Duties (SoD) Conflicts in P2P & GL | Critical | 29 | 8,067,143 |
| `AUD-04` | Off-Hours, Weekend & Round-Sum Manual GL Adjustments | High | 32 | 15,450,000 |
| `AUD-05` | Vendor Master Collusion (Shared Bank Accounts) & Dormant Payments | High | 11 | 1,097,053 |
| `AUD-06` | Non-PO High-Value Spend & GSTIN Input Tax Credit Mismatches | Medium | 198 | 38,548,883 |

- **Benford's Law (AP Invoices):** MAD `0.01877` (`Nonconformity (Audit Review)`), flagging first-digit spikes on digits `3`, `4`, and `9` caused by threshold structuring below INR 50k and INR 100k approval ceilings.
- **ML Anomaly Detection:** `IsolationForest` + cost-center robust Modified Z-Score flags `689` invoices with per-transaction risk scores (0–100) and plain-English reason codes.

---

## Key Capabilities

1. **Forensic & Statistical Engine (`backend/analytics/`)**
   - First-digit Benford's Law Chi-square, continuity-corrected Z-stat, and Nigrini MAD conformity checks (`benford.py`).
   - Exact and fuzzy near-duplicate invoice matching via `RapidFuzz` within 10-day windows (`duplicates.py`).
   - Rolling 72-hour Split-PO structuring detection, P2P/GL Segregation of Duties checks, weekend/off-hours manual GL override screening, shared bank account detection, dormant vendor payouts, and GSTIN validation (`controls.py`).
   - Multivariate `IsolationForest` + Modified Z-Score risk scoring (`ml_anomaly.py`).
2. **Agentic Audit Copilot & Policy RAG (`backend/agent/`)**
   - BM25 retrieval over versioned markdown audit SOPs (`data/policies/`).
   - Multi-step tool-calling agent (`get_audit_kpis`, `query_ledger_sql`, `get_benford_diagnostics`, `get_duplicate_invoices`, `get_split_po_clusters`, `get_sod_conflicts`, `get_risky_gl_entries`, `get_vendor_risk_profile`, `lookup_audit_policy`, `draft_audit_memo`).
   - Supports live Gemini tool calling when `GEMINI_API_KEY` is set, with an automatic deterministic local agent fallback so every workflow runs offline without an API key.
3. **FastAPI Backend, Live CSV Ingestion & Executive Exports (`backend/main.py`, `backend/reports/`)**
   - Endpoints for executive KPIs, 5-Cs findings, forensics, controls, ad-hoc read-only DuckDB SQL (`/api/sql`), live AP CSV batch upload (`/api/upload/invoices`), ReportLab Audit Committee PDF export (`/api/reports/export-pdf`), and CSV export (`/api/reports/export-anomalies-csv`).
4. **React + Tailwind Dashboard (`frontend/`)**
   - 5 tabs: Executive Overview, 5-Cs Audit Findings, Forensics & ML Lab, Controls & Vendors (with live CSV upload), and AI Audit Copilot & DuckDB SQL Workbench.

---

## Quickstart

### 1. Backend & Built UI (Single Command)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:8000` in your browser (Swagger docs at `http://127.0.0.1:8000/docs`). On first startup, `run.py` automatically generates the deterministic ERP CSVs and builds `data/generated/auditpulse.duckdb`.

### 2. Optional: Frontend Dev Server

```bash
cd frontend
npm install
npm run dev
```

### 3. Optional: Enable Live Gemini Tool Calling

Copy `.env.example` to `.env` and add your `GEMINI_API_KEY`. Without a key, the local audit agent executes the exact same DuckDB, forensic, and Policy RAG tools deterministically.

---

## Tests

```bash
python -m pytest -v
```

Covers DuckDB SQL injection/mutation guardrails, ground-truth anomaly recall across duplicates, SoD, Split-POs, risky GL entries, and non-PO/GSTIN checks, Benford conformity math, Policy RAG + Copilot traces, and FastAPI endpoints including PDF/CSV generation.
