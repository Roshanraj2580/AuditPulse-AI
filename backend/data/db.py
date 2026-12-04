"""DuckDB data store initialization and SQL analytical query layer."""

from __future__ import annotations

from pathlib import Path
import duckdb
import pandas as pd

from backend.config import DB_PATH, GENERATED_DIR
from backend.data.generate_erp_data import generate_erp_dataset


def ensure_database(db_path: Path | None = None, force_rebuild: bool = False) -> Path:
    target = db_path or DB_PATH
    csv_dir = target.parent
    required_csvs = [
        "employees.csv",
        "vendors.csv",
        "purchase_orders.csv",
        "ap_invoices.csv",
        "gl_journal_entries.csv",
    ]
    if force_rebuild or not all((csv_dir / name).exists() for name in required_csvs):
        generate_erp_dataset(output_dir=csv_dir)

    if force_rebuild or not target.exists():
        if target.exists():
            target.unlink()
        con = duckdb.connect(str(target))
        try:
            for tbl in ["employees", "vendors", "purchase_orders", "ap_invoices", "gl_journal_entries"]:
                csv_file = (csv_dir / f"{tbl}.csv").as_posix()
                con.execute(f"CREATE TABLE {tbl} AS SELECT * FROM read_csv_auto('{csv_file}', header=True)")

            # Analytical view joining AP invoices with vendor master and PO metadata
            con.execute("""
                CREATE OR REPLACE VIEW v_ap_enriched AS
                SELECT
                    i.*,
                    v.vendor_name,
                    v.gstin AS vendor_master_gstin,
                    v.bank_account_hash,
                    v.status AS vendor_status,
                    v.onboarded_by AS vendor_onboarded_by,
                    p.po_amount,
                    p.po_date,
                    p.created_by AS po_created_by,
                    p.approved_by AS po_approved_by
                FROM ap_invoices i
                LEFT JOIN vendors v ON i.vendor_id = v.vendor_id
                LEFT JOIN purchase_orders p ON i.po_id = p.po_id
            """)
        finally:
            con.close()
    return target


def get_connection(db_path: Path | None = None, read_only: bool = True) -> duckdb.DuckDBPyConnection:
    target = ensure_database(db_path)
    return duckdb.connect(str(target), read_only=read_only)


def run_readonly_sql(sql: str, db_path: Path | None = None, limit: int = 200) -> pd.DataFrame:
    """Execute a read-only SELECT query safely against DuckDB."""
    stripped = sql.strip().rstrip(";")
    upper = stripped.upper()
    if not (upper.startswith("SELECT") or upper.startswith("WITH")):
        raise ValueError("Only read-only SELECT/WITH queries are permitted.")
    forbidden = ("INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER ", "CREATE ", "TRUNCATE ", "COPY ", "ATTACH ")
    if any(tok in upper for tok in forbidden):
        raise ValueError("Mutating SQL keywords are blocked in audit query tool.")

    con = get_connection(db_path, read_only=True)
    try:
        df = con.execute(f"SELECT * FROM ({stripped}) AS _q LIMIT {int(limit)}").fetchdf()
        return df
    finally:
        con.close()


def ingest_custom_invoices_csv(df: pd.DataFrame, db_path: Path | None = None) -> int:
    """Load user-uploaded AP invoice rows into DuckDB for live ad-hoc audit."""
    required = {"invoice_id", "invoice_number", "vendor_id", "invoice_date", "amount"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Uploaded CSV missing required columns: {sorted(missing)}")

    norm = df.copy()
    defaults = {
        "po_id": "",
        "cost_center": "General & Admin",
        "category": "Uploaded Batch",
        "posting_ts": norm["invoice_date"].astype(str) + " 12:00:00",
        "tax_amount": (norm["amount"].astype(float) * 0.18).round(2),
        "gstin_on_invoice": "",
        "created_by": "UPLOAD_USER",
        "approved_by": "PENDING_REVIEW",
        "payment_status": "PENDING",
    }
    for col, default_val in defaults.items():
        if col not in norm.columns:
            norm[col] = default_val

    target = ensure_database(db_path)
    con = duckdb.connect(str(target), read_only=False)
    try:
        con.register("_uploaded_invoices", norm)
        con.execute("""
            INSERT INTO ap_invoices
            SELECT
                CAST(invoice_id AS VARCHAR),
                CAST(invoice_number AS VARCHAR),
                CAST(vendor_id AS VARCHAR),
                CAST(COALESCE(po_id, '') AS VARCHAR),
                CAST(cost_center AS VARCHAR),
                CAST(category AS VARCHAR),
                CAST(invoice_date AS VARCHAR),
                CAST(posting_ts AS VARCHAR),
                CAST(amount AS DOUBLE),
                CAST(tax_amount AS DOUBLE),
                CAST(COALESCE(gstin_on_invoice, '') AS VARCHAR),
                CAST(created_by AS VARCHAR),
                CAST(approved_by AS VARCHAR),
                CAST(payment_status AS VARCHAR)
            FROM _uploaded_invoices
        """)
    finally:
        con.close()
    return len(norm)
