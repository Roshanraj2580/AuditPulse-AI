"""FastAPI application for AuditPulse AI."""

from __future__ import annotations

from contextlib import asynccontextmanager
import io
import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend.agent.copilot import AuditCopilot
from backend.agent.policy_rag import PolicyKnowledgeBase
from backend.analytics.engine import AuditEngine
from backend.config import FRONTEND_DIST_DIR
from backend.data.db import ensure_database, ingest_custom_invoices_csv, run_readonly_sql
from backend.reports.pdf_export import generate_audit_pdf
from backend.schemas import CopilotQueryRequest, PolicySearchRequest, SqlQueryRequest

engine = AuditEngine()
policy_kb = PolicyKnowledgeBase()
copilot = AuditCopilot(engine, policy_kb)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_database()
    engine.run_full_audit()
    yield


app = FastAPI(
    title="AuditPulse AI",
    description="Agentic Financial Forensics, Internal Audit & Advisory API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "AuditPulse AI"}


@app.get("/api/overview")
def get_overview() -> dict:
    audit = engine.run_full_audit()
    return {
        "kpis": audit["kpis"],
        "findings": [
            {k: v for k, v in f.items() if k != "samples"}
            for f in audit["findings"]
        ],
        "cost_center_summary": audit["cost_center_summary"],
        "monthly_trend": audit["monthly_trend"],
        "benford_ap": audit["benford"]["ap_invoices"],
    }


@app.get("/api/findings")
def get_findings(severity: str | None = Query(default=None)) -> dict:
    audit = engine.run_full_audit()
    findings = audit["findings"]
    if severity:
        findings = [f for f in findings if f["severity"].lower() == severity.lower()]
    return {"findings": findings}


@app.get("/api/forensics")
def get_forensics(
    limit: int = Query(default=50, ge=5, le=200),
    cost_center: str | None = Query(default=None),
) -> dict:
    audit = engine.run_full_audit()
    ml_rows = audit["ml_anomalies"]
    if cost_center:
        ml_rows = [r for r in ml_rows if r["cost_center"].lower() == cost_center.lower()]
    return {
        "benford": audit["benford"],
        "ml_anomalies": ml_rows[:limit],
        "duplicates": audit["duplicates"][:limit],
        "risky_gl": audit["risky_gl"][:limit],
    }


@app.get("/api/controls")
def get_controls(limit: int = Query(default=50, ge=5, le=200)) -> dict:
    audit = engine.run_full_audit()
    return {
        "split_pos": audit["split_pos"][:limit],
        "sod_violations": audit["sod_violations"][:limit],
        "compliance": {
            "shared_bank_accounts": audit["compliance"]["shared_bank_accounts"],
            "dormant_vendor_payments": audit["compliance"]["dormant_vendor_payments"][:limit],
            "non_po_high_value": audit["compliance"]["non_po_high_value"][:limit],
            "gst_mismatches": audit["compliance"]["gst_mismatches"][:limit],
        },
        "high_risk_vendors": audit["high_risk_vendors"][:limit],
    }


@app.post("/api/agent/investigate")
def agent_investigate(req: CopilotQueryRequest) -> dict:
    return copilot.investigate(req.question)


@app.post("/api/sql")
def execute_sql(req: SqlQueryRequest) -> dict:
    try:
        df = run_readonly_sql(req.sql, limit=req.limit)
        return {
            "row_count": len(df),
            "columns": list(df.columns),
            "rows": df.to_dict("records"),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"SQL execution failed: {exc}") from exc


@app.post("/api/policies/search")
def search_policies(req: PolicySearchRequest) -> dict:
    return {"results": policy_kb.search(req.query, top_k=req.top_k)}


@app.post("/api/upload/invoices")
async def upload_invoices_csv(file: UploadFile = File(...)) -> dict:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a valid .csv file.")
    raw = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(raw))
        inserted = ingest_custom_invoices_csv(df)
        engine.invalidate()
        audit = engine.run_full_audit(force_refresh=True)
        return {
            "status": "ingested",
            "rows_added": inserted,
            "total_ap_invoices": audit["kpis"]["total_ap_invoices"],
            "total_flagged_exposure": audit["kpis"]["total_flagged_exposure"],
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to ingest CSV: {exc}") from exc


@app.post("/api/audit/reset")
def reset_dataset() -> dict:
    ensure_database(force_rebuild=True)
    engine.invalidate()
    audit = engine.run_full_audit(force_refresh=True)
    return {"status": "reset", "kpis": audit["kpis"]}


@app.get("/api/reports/export-pdf")
def export_pdf_report() -> Response:
    audit = engine.run_full_audit()
    pdf_bytes = generate_audit_pdf(audit)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=AuditPulse_Executive_Audit_Report.pdf"},
    )


@app.get("/api/reports/export-anomalies-csv")
def export_anomalies_csv() -> StreamingResponse:
    audit = engine.run_full_audit()
    df = pd.DataFrame(audit["ml_anomalies"])
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=auditpulse_flagged_invoices.csv"},
    )


# Serve built React frontend when available
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = FRONTEND_DIST_DIR / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_DIR / "index.html")
