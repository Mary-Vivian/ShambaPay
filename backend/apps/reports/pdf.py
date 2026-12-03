"""PDF reports built with ReportLab (pure Python, no system libraries to install)."""

import io

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.common.money import q2

GREEN = colors.HexColor("#1f6f43")
STYLES = getSampleStyleSheet()


def _label(v):
    return (v or "").replace("_", " ").title()


def _table(data, col_widths, numeric_cols=()):
    t = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), GREEN),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d3cc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f7f4")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    for c in numeric_cols:
        style.append(("ALIGN", (c, 1), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def _footer(org_name):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.grey)
        canvas.drawString(15 * mm, 8 * mm, f"{org_name} · generated {timezone.localtime():%d %b %Y %H:%M} EAT")
        canvas.drawRightString(doc.pagesize[0] - 15 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return draw


def traceability_report(lot, rows):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"{lot.lot_code} traceability",
    )
    totals = lot.totals()
    story = [
        Paragraph(f"Traceability report · {lot.lot_code}", STYLES["Title"]),
        Paragraph(
            f"{lot.organization.name} · Crop: {_label(lot.crop)} {_label(lot.variety)} · Grade: {_label(lot.grade) or 'mixed'} · "
            f"Status: {lot.get_status_display()} · Buyer: {lot.buyer.name if lot.buyer else 'not assigned'}",
            STYLES["Normal"],
        ),
        Paragraph(
            f"{totals['deliveries']} deliveries from {totals['farmers']} farmers · total net weight {totals['net_kg']} kg",
            STYLES["Normal"],
        ),
        Spacer(1, 6 * mm),
    ]
    data = [
        [
            "Receipt",
            "Farmer code",
            "Farmer",
            "Village / ward",
            "County",
            "Delivered",
            "Collection point",
            "Grade",
            "Net kg",
            "Dry matter %",
            "Maturity",
        ]
    ]
    for r in rows:
        data.append(
            [
                r["receipt_no"],
                r["farmer_code"],
                r["farmer_name"],
                ", ".join(filter(None, [r["village"], r["ward"]])),
                r["county"],
                r["delivered_at"].strftime("%d %b %Y %H:%M"),
                r["collection_point"],
                _label(r["grade"]),
                f"{r['net_kg']:.2f}",
                "" if r["dry_matter_pct"] is None else f"{r['dry_matter_pct']:.1f}",
                {True: "Pass", False: "Fail", None: "n/a"}[r["maturity_pass"]],
            ]
        )
    widths = [30, 22, 38, 38, 22, 30, 32, 22, 18, 20, 17]
    story.append(_table(data, [w * mm for w in widths], numeric_cols=(8, 9)))
    doc.build(story, onFirstPage=_footer(lot.organization.name), onLaterPages=_footer(lot.organization.name))
    return buf.getvalue()


def farmer_statement(st):
    farmer = st["farmer"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Statement {farmer.farmer_code}",
    )
    story = [
        Paragraph(f"Farmer statement · {farmer.full_name}", STYLES["Title"]),
        Paragraph(
            f"{farmer.organization.name} · {farmer.farmer_code} · M-Pesa {farmer.mpesa_phone} · {farmer.collection_point.name}",
            STYLES["Normal"],
        ),
        Paragraph(f"Period {st['start']:%d %b %Y} to {st['end']:%d %b %Y}", STYLES["Normal"]),
        Spacer(1, 5 * mm),
    ]
    data = [["Date", "Type", "Reference / note", "Amount (KES)", "Balance (KES)"]]
    data.append(["", "Opening balance", "", "", f"{q2(st['opening_balance']):,.2f}"])
    for row in st["rows"]:
        e = row["entry"]
        data.append(
            [
                e.entry_date.strftime("%d %b %Y"),
                e.get_entry_type_display(),
                Paragraph(e.note or e.ref_type, STYLES["BodyText"]),
                f"{e.amount:,.2f}",
                f"{row['running_balance']:,.2f}",
            ]
        )
    data.append(["", "Closing balance", "", "", f"{q2(st['closing_balance']):,.2f}"])
    story.append(_table(data, [24 * mm, 30 * mm, 76 * mm, 25 * mm, 25 * mm], numeric_cols=(3, 4)))
    story.append(Spacer(1, 5 * mm))
    t = st["totals"]
    summary = [
        ["Deliveries", "Adjustments", "Deductions", "Advances", "Payments"],
        [
            f"{t['delivery_credit']:,.2f}",
            f"{t['adjustment']:,.2f}",
            f"{t['deduction']:,.2f}",
            f"{t['advance']:,.2f}",
            f"{t['payment']:,.2f}",
        ],
    ]
    story.append(_table(summary, [36 * mm] * 5, numeric_cols=(0, 1, 2, 3, 4)))
    doc.build(story, onFirstPage=_footer(farmer.organization.name), onLaterPages=_footer(farmer.organization.name))
    return buf.getvalue()
