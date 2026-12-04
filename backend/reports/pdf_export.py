"""Executive Audit Committee PDF generator using ReportLab."""

from __future__ import annotations

import io
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_audit_pdf(audit_data: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="AuditPulse AI - Internal Audit & Advisory Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AuditTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "AuditSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "AuditH2",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "AuditBody",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1e293b"),
    )

    kpis = audit_data["kpis"]
    ben_ap = audit_data["benford"]["ap_invoices"]

    story = [
        Paragraph("AuditPulse AI — Internal Audit & Financial Advisory Briefing", title_style),
        Paragraph(
            f"Generated {datetime.now().strftime('%d %b %Y, %H:%M IST')} | Scope: FY26 ERP Procure-to-Pay & General Ledger Forensics",
            subtitle_style,
        ),
        Paragraph("1. Executive Risk Summary", h2_style),
    ]

    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        [
            "AP Invoices Audited",
            f"{kpis['total_ap_invoices']:,}",
            "Total AP Spend",
            f"INR {kpis['total_ap_spend']:,.0f}",
        ],
        [
            "GL Entries Audited",
            f"{kpis['total_gl_entries']:,}",
            "Total Flagged Exposure",
            f"INR {kpis['total_flagged_exposure']:,.0f}",
        ],
        [
            "Duplicate AP Leakage",
            f"INR {kpis['recoverable_duplicate_leakage']:,.0f}",
            "ML Outliers Flagged",
            f"{kpis['ml_anomalies_count']} invoices",
        ],
        [
            "Benford AP Conformity",
            ben_ap["conformity"],
            "Benford AP MAD",
            f"{ben_ap['mad']:.5f} (p={ben_ap['p_value']:.4f})",
        ],
    ]
    kpi_table = Table(kpi_rows, colWidths=[42 * mm, 46 * mm, 44 * mm, 46 * mm])
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#f1f5f9")),
        ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#f1f5f9")),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([kpi_table, Spacer(1, 8)])

    story.append(Paragraph("2. Control Findings & Management Advisory (5-Cs Summary)", h2_style))
    for f in audit_data["findings"]:
        story.append(
            Paragraph(
                f"<b>[{f['severity'].upper()}] {f['finding_id']}: {f['title']}</b> "
                f"({f['affected_count']} exceptions | Exposure: INR {f['financial_exposure']:,.0f})",
                body_style,
            )
        )
        story.append(Paragraph(f"<b>Condition:</b> {f['condition']}", body_style))
        story.append(Paragraph(f"<b>Criteria:</b> {f['criteria']}", body_style))
        story.append(Paragraph(f"<b>Effect:</b> {f['effect']}", body_style))
        story.append(Paragraph(f"<b>Recommendation:</b> {f['recommendation']}", body_style))
        story.append(Spacer(1, 6))

    doc.build(story)
    return buf.getvalue()
