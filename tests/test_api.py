"""Integration tests for FastAPI endpoints and PDF/CSV exports."""

from fastapi.testclient import TestClient

from backend.main import app


def test_api_endpoints_and_exports():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        ov = client.get("/api/overview")
        assert ov.status_code == 200
        data = ov.json()
        assert data["kpis"]["total_ap_invoices"] >= 4900
        assert len(data["findings"]) == 6

        fd = client.get("/api/findings?severity=Critical")
        assert fd.status_code == 200
        assert all(f["severity"] == "Critical" for f in fd.json()["findings"])

        fo = client.get("/api/forensics?limit=15")
        assert fo.status_code == 200
        assert len(fo.json()["ml_anomalies"]) <= 15

        ct = client.get("/api/controls")
        assert ct.status_code == 200
        assert len(ct.json()["split_pos"]) > 0

        ag = client.post("/api/agent/investigate", json={"question": "Show duplicate invoice exposure"})
        assert ag.status_code == 200
        assert len(ag.json()["tool_trace"]) >= 2

        sql_ok = client.post("/api/sql", json={"sql": "SELECT cost_center, COUNT(*) AS n FROM ap_invoices GROUP BY 1"})
        assert sql_ok.status_code == 200
        assert sql_ok.json()["row_count"] >= 5

        sql_bad = client.post("/api/sql", json={"sql": "DROP TABLE ap_invoices"})
        assert sql_bad.status_code == 400

        pdf = client.get("/api/reports/export-pdf")
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF")

        csv_resp = client.get("/api/reports/export-anomalies-csv")
        assert csv_resp.status_code == 200
        assert "invoice_id" in csv_resp.text
