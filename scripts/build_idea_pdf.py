"""Generate the Kestrel Idea Submission PDF (Theme 3, PanIIT Odisha 2027).

Embeds all 6 generated visuals from docs/visuals/, full hardware BOM,
honest evaluation & compliance notes, zero source code, and corrected team roles.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
VISUALS = ROOT / "docs" / "visuals"
OUT_PDF = ROOT / "Kestrel_Idea_Submission_2027.pdf"

# Palette — matches the 6 generated dark-navy Kestrel infographics
NAVY = colors.HexColor("#0F172A")
NAVY_MID = colors.HexColor("#1E293B")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")
LIGHT_BG = colors.HexColor("#F8FAFC")
TINT_BLUE = colors.HexColor("#E0F2FE")
TINT_GREEN = colors.HexColor("#ECFDF5")
TINT_AMBER = colors.HexColor("#FFFBEB")
TINT_RED = colors.HexColor("#FEF2F2")

SKY = colors.HexColor("#0284C7")
SKY_BRIGHT = colors.HexColor("#38BDF8")
AMBER = colors.HexColor("#D97706")
AMBER_BRIGHT = colors.HexColor("#F59E0B")
EMERALD = colors.HexColor("#059669")
CRIMSON = colors.HexColor("#DC2626")
WHITE = colors.white

PAGE_W, PAGE_H = A4
MARGIN = 13 * mm
CONTENT_W = PAGE_W - 2 * MARGIN


def scaled_image(path: Path, max_w: float, max_h: float | None = None) -> Image:
    """Return a ReportLab Image preserving exact aspect ratio."""
    with PILImage.open(path) as im:
        iw, ih = im.size
    ratio = ih / iw
    w = max_w
    h = w * ratio
    if max_h is not None and h > max_h:
        h = max_h
        w = h / ratio
    img = Image(str(path), width=w, height=h)
    img.hAlign = "CENTER"
    return img


def make_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "kicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=AMBER_BRIGHT,
            spaceAfter=6,
        ),
        "cover_title": ParagraphStyle(
            "cover_title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=38,
            leading=42,
            textColor=WHITE,
            alignment=TA_LEFT,
            spaceAfter=6,
        ),
        "cover_tag": ParagraphStyle(
            "cover_tag",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=18,
            textColor=SKY_BRIGHT,
            spaceAfter=10,
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10.5,
            leading=15,
            textColor=colors.HexColor("#CBD5E1"),
            spaceAfter=14,
        ),
        "section_num": ParagraphStyle(
            "section_num",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=SKY,
            spaceBefore=2,
            spaceAfter=1,
        ),
        "h1": ParagraphStyle(
            "h1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            textColor=NAVY,
            spaceBefore=0,
            spaceAfter=3,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=9.8,
            leading=12.5,
            textColor=NAVY_MID,
            spaceBefore=5,
            spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.3,
            leading=11.4,
            textColor=SLATE,
            alignment=TA_JUSTIFY,
            spaceAfter=3.5,
        ),
        "bullet": ParagraphStyle(
            "bullet",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.1,
            leading=11.0,
            textColor=SLATE,
            leftIndent=9,
            firstLineIndent=-6,
            spaceAfter=2,
        ),
        "caption": ParagraphStyle(
            "caption",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=7.2,
            leading=9.2,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=4,
        ),
        "th": ParagraphStyle(
            "th",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.5,
            leading=9.2,
            textColor=WHITE,
            alignment=TA_LEFT,
        ),
        "td": ParagraphStyle(
            "td",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.3,
            leading=9.4,
            textColor=SLATE,
            alignment=TA_LEFT,
        ),
        "td_bold": ParagraphStyle(
            "td_bold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.3,
            leading=9.4,
            textColor=NAVY,
            alignment=TA_LEFT,
        ),
        "callout": ParagraphStyle(
            "callout",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.9,
            leading=10.6,
            textColor=NAVY_MID,
            alignment=TA_LEFT,
        ),
        "kpi_val": ParagraphStyle(
            "kpi_val",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=18,
            textColor=AMBER_BRIGHT,
            alignment=TA_CENTER,
        ),
        "kpi_lbl": ParagraphStyle(
            "kpi_lbl",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=colors.HexColor("#E2E8F0"),
            alignment=TA_CENTER,
        ),
        "small_light": ParagraphStyle(
            "small_light",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=11.5,
            textColor=colors.HexColor("#E2E8F0"),
        ),
        "small_light_bold": ParagraphStyle(
            "small_light_bold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.3,
            leading=11.5,
            textColor=WHITE,
        ),
    }


def section_header(num_label: str, title: str, st: dict[str, ParagraphStyle]) -> list:
    accent = Table([[""]], colWidths=[CONTENT_W], rowHeights=[2.2])
    accent.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SKY),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return [
        Paragraph(num_label.upper(), st["section_num"]),
        Paragraph(title, st["h1"]),
        accent,
        Spacer(1, 5),
    ]


def callout_box(
    title: str,
    text: str,
    bg: colors.Color,
    bar_color: colors.Color,
    st: dict[str, ParagraphStyle],
) -> Table:
    inner = Paragraph(f"<b>{title}</b><br/>{text}", st["callout"])
    t = Table([[inner]], colWidths=[CONTENT_W])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, bar_color),
                ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def styled_table(
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    st: dict[str, ParagraphStyle],
    header_bg: colors.Color = NAVY,
    bold_first: bool = True,
) -> Table:
    data = [[Paragraph(h, st["th"]) for h in headers]]
    for row in rows:
        data.append(
            [
                Paragraph(cell, st["td_bold"] if (bold_first and idx == 0) else st["td"])
                for idx, cell in enumerate(row)
            ]
        )
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3.2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
            ]
        )
    )
    return t


def figure_block(img_name: str, caption: str, st: dict[str, ParagraphStyle], max_h: float = 82 * mm) -> KeepTogether:
    img = scaled_image(VISUALS / img_name, max_w=CONTENT_W, max_h=max_h)
    frame = Table([[img]], colWidths=[CONTENT_W])
    frame.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("BOX", (0, 0), (-1, -1), 0.7, NAVY_MID),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    return KeepTogether([Spacer(1, 3), frame, Paragraph(caption, st["caption"])])


def draw_cover_bg(canvas, doc) -> None:
    canvas.saveState()
    # Full dark-navy background
    canvas.setFillColor(NAVY)
    canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    # Decorative subtle accent bands
    canvas.setFillColor(colors.HexColor("#172554"))
    canvas.rect(0, PAGE_H - 96 * mm, PAGE_W, 96 * mm, stroke=0, fill=1)
    canvas.setFillColor(AMBER_BRIGHT)
    canvas.rect(0, PAGE_H - 3.5 * mm, PAGE_W, 3.5 * mm, stroke=0, fill=1)
    canvas.setFillColor(SKY_BRIGHT)
    canvas.rect(MARGIN, PAGE_H - 22 * mm, 26 * mm, 1.8 * mm, stroke=0, fill=1)
    # Bottom thin strip
    canvas.setFillColor(EMERALD)
    canvas.rect(0, 0, PAGE_W, 2.5 * mm, stroke=0, fill=1)
    canvas.setFont("Helvetica", 7.8)
    canvas.setFillColor(colors.HexColor("#94A3B8"))
    canvas.drawString(MARGIN, 8 * mm, "Road Safety Hackathon 2027  •  PanIIT Odisha Summit, Bhubaneswar")
    canvas.drawRightString(PAGE_W - MARGIN, 8 * mm, "Submission Date: December 2026")
    canvas.restoreState()


def draw_inner_page(canvas, doc) -> None:
    canvas.saveState()
    # Header line
    canvas.setFillColor(NAVY)
    canvas.rect(0, PAGE_H - 10 * mm, PAGE_W, 10 * mm, stroke=0, fill=1)
    canvas.setFillColor(AMBER_BRIGHT)
    canvas.rect(0, PAGE_H - 10.9 * mm, PAGE_W, 0.9 * mm, stroke=0, fill=1)
    canvas.setFont("Helvetica-Bold", 7.8)
    canvas.setFillColor(WHITE)
    canvas.drawString(MARGIN, PAGE_H - 6.7 * mm, "KESTREL  |  IDEA SUBMISSION DOCUMENT")
    canvas.setFont("Helvetica", 7.4)
    canvas.setFillColor(colors.HexColor("#CBD5E1"))
    canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 6.7 * mm, "Theme 3: Emergency Care that Saves Crash Victims")

    # Footer
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(MARGIN, 11 * mm, PAGE_W - MARGIN, 11 * mm)
    canvas.setFont("Helvetica", 7.3)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 7 * mm, "Kestrel — PanIIT Odisha Road Safety Innovation Challenge & Hackathon 2027")
    canvas.drawRightString(PAGE_W - MARGIN, 7 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf() -> Path:
    st = make_styles()
    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=14 * mm,
        bottomMargin=13 * mm,
        title="Kestrel — Idea Submission Document (Road Safety Hackathon 2027)",
        author="Girish M, Arun Kumar PV, Mrityun Jay G, Abishek Mathivanan",
        subject="Theme 3: Emergency Care that Saves Crash Victims",
    )

    story: list = []

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 1 — COVER PAGE
    # ═══════════════════════════════════════════════════════════════════════
    story.append(Spacer(1, 14 * mm))
    story.append(Paragraph("ROAD SAFETY INNOVATION CHALLENGE &amp; HACKATHON 2027", st["kicker"]))
    story.append(Paragraph("KESTREL", st["cover_title"]))
    story.append(
        Paragraph(
            "Sees When It Can. Hears When It Can't. Calls 108 in Seconds.",
            st["cover_tag"],
        )
    )
    story.append(
        Paragraph(
            "An under-Rs. 5,000, DPDP-ready multimodal retrofit node that turns passive roadside CCTVs "
            "and legacy village/panchayat DVRs on non-ATMS State Highways and rural blackspots into "
            "active Golden-Hour crash detectors — feeding <b>108 / 112 / NHAI-1033</b> and "
            "<b>iRAD/eDAR</b> workflows.",
            st["cover_sub"],
        )
    )

    # Theme pill box
    theme_box = Table(
        [[Paragraph("<b>SELECTED THEME:</b>  Theme 3 — Emergency Care that Saves Crash Victims", st["small_light_bold"])]],
        colWidths=[CONTENT_W],
    )
    theme_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0C4A6E")),
                ("LINEBEFORE", (0, 0), (0, -1), 4, SKY_BRIGHT),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(theme_box)
    story.append(Spacer(1, 10 * mm))

    # 4 KPI Cards on cover
    kpi_w = (CONTENT_W - 9 * mm) / 4
    kpi_data = [
        [
            Paragraph("49.6", st["kpi_val"]),
            "",
            Paragraph("≤ Rs. 5,000", st["kpi_val"]),
            "",
            Paragraph("24 Bytes", st["kpi_val"]),
            "",
            Paragraph("May 2027", st["kpi_val"]),
        ],
        [
            Paragraph("Odisha 2024 deaths\nper 100 crashes", st["kpi_lbl"]),
            "",
            Paragraph("Target Stage-1\nfield node BOM", st["kpi_lbl"]),
            "",
            Paragraph("WPC IN865 LoRa\ndead-zone alert", st["kpi_lbl"]),
            "",
            Paragraph("DPDP Rules 2025\nready by design", st["kpi_lbl"]),
        ],
    ]
    kpi_tbl = Table(
        kpi_data,
        colWidths=[kpi_w, 3 * mm, kpi_w, 3 * mm, kpi_w, 3 * mm, kpi_w],
    )
    kpi_styles = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 10),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
        ("TOPPADDING", (0, 1), (-1, 1), 0),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
    ]
    for col in (0, 2, 4, 6):
        kpi_styles.append(("BACKGROUND", (col, 0), (col, 1), NAVY_MID))
        kpi_styles.append(("BOX", (col, 0), (col, 1), 0.7, colors.HexColor("#334155")))
        kpi_styles.append(("LINEABOVE", (col, 0), (col, 0), 2.5, AMBER_BRIGHT))
    kpi_tbl.setStyle(TableStyle(kpi_styles))
    story.append(kpi_tbl)
    story.append(Spacer(1, 12 * mm))

    # Cover Metadata Summary
    meta_rows = [
        ["Event & Venue", "PanIIT Odisha Summit 2027  •  Mayfair Sanctuary, Bhubaneswar"],
        ["Submission Type", "Idea Submission Document (with Proof-of-Concept Architecture & Visuals)"],
        ["Problem Focus", "Non-ATMS State Highways, rural district blackspots & legacy village/panchayat DVRs"],
        ["Road Users Protected", "Two-wheeler riders, pedestrians, rural motorists, commercial & older vehicles (vehicle-agnostic)"],
        ["Prior Concept Origin", "Evolved from Tech_Doomz August 2026 EchoNet-X proposal — 8 critical highway flaws fixed"],
        ["PoC Honesty Boundary", "Software pipeline LIVE on laptop & RPi 4; radio/IMU/radar hardware simulated until Jan 9 build"],
    ]
    meta_tbl = Table(
        [[Paragraph(f"<b>{k}</b>", st["small_light_bold"]), Paragraph(v, st["small_light"])] for k, v in meta_rows],
        colWidths=[44 * mm, CONTENT_W - 44 * mm],
    )
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY_MID),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#334155")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(meta_tbl)
    story.append(Spacer(1, 12 * mm))

    # Team Table on Cover
    team_header = Paragraph("<b>TEAM MEMBERS &amp; ROLES</b>", st["kicker"])
    story.append(team_header)
    cover_team_rows = [
        ["Girish M", "Embedded Engineer & IoT Engineer"],
        ["Arun Kumar PV", "Embedded Engineer & IoT Engineer"],
        ["Mrityun Jay G", "Embedded Engineer & IoT Engineer"],
        [
            "Abishek Mathivanan",
            "ML Trainer, ML Tester, AI Engineer, Frontend Developer, Backend Developer, Vibe-Coder, Marketing Analyst & Entrepreneur",
        ],
    ]
    cover_team = Table(
        [[Paragraph(f"<b>{n}</b>", st["small_light_bold"]), Paragraph(r, st["small_light"])] for n, r in cover_team_rows],
        colWidths=[44 * mm, CONTENT_W - 44 * mm],
    )
    cover_team.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#172033")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#334155")),
                ("LINEBEFORE", (0, 0), (0, -1), 3, SKY_BRIGHT),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(cover_team)

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 2 — EXECUTIVE SUMMARY, THEME 3 & PROBLEM DEFINITION
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 01", "Executive Summary, Theme Fit & Problem Definition", st))

    story.append(
        Paragraph(
            "Every year, thousands of crash victims on Indian rural roads and State Highways lose the "
            "<b>Golden Hour</b> simply because no one saw the crash and no one called <b>108</b> in time. "
            "Existing village, panchayat, and roadside CCTVs are passive recorders — nobody watches them "
            "at 2 AM in rain, fog, or pitch darkness. <b>Kestrel</b> is an under-Rs. 5,000, privacy-first "
            "retrofit box that attaches to existing CCTVs or legacy DVRs, listens and watches simultaneously, "
            "verifies real stopped-wreckage crashes, protects bystander privacy under India's "
            "<b>DPDP Rules 2025</b>, and dispatches structured alerts to <b>108 / 112 / NHAI-1033 / iRAD</b> "
            "— even in cellular dead zones via legal <b>IN865 LoRa</b>.",
            st["body"],
        )
    )

    story.append(Paragraph("Why Theme 3: Emergency Care that Saves Crash Victims", st["h2"]))
    story.append(
        Paragraph(
            "Kestrel stays strictly on <b>Theme 3</b> and directly targets three core pillars: "
            "<b>(1) Crash Detection</b> across blind, unlit, and rainy roads; "
            "<b>(2) Emergency Alerts</b> through dead-zone LoRa and iRAD/eDAR-ready JSON payloads; and "
            "<b>(3) First-Responder Tools</b> via actionable triage tiers, edge-blurred evidence snapshots, "
            "and an offline Golden-Hour Trauma Center vs. PHC readiness card. It is <i>not</i> a generic "
            "traffic-flow or navigation tool.",
            st["body"],
        )
    )

    # Evidence Table
    ev_rows = [
        [
            "India (MoRTH 2024)",
            "36.3 deaths per 100 accidents (up from 21.6 in 2005)",
            "Crashes are getting deadlier; rural areas account for 70.8% of road deaths.",
        ],
        [
            "Odisha (2024)",
            "12,375 accidents • 6,142 deaths (~49.6% severity)",
            "Nearly 1 in 2 crashes in Odisha is fatal — significantly above national severity.",
        ],
        [
            "Khurda District (2024)",
            "1,189 accidents • 374 deaths • 1,031 injuries",
            "High-priority local corridor anchoring our Bhubaneswar / NH-16 / SH trauma card.",
        ],
        [
            "Policy Alignment",
            "CoERS (IIT Madras) – Odisha MoU (23 Dec 2024)",
            "Supports data-driven 5E + Empathy road safety response across district blackspots.",
        ],
    ]
    story.append(
        styled_table(
            ["Evidence Scope", "Verified Key Figure", "Why It Matters for Kestrel"],
            ev_rows,
            [36 * mm, 64 * mm, CONTENT_W - 100 * mm],
            st,
        )
    )
    story.append(Spacer(1, 5))

    story.append(Paragraph("Exact Gap: Why We Do NOT Duplicate NHAI ATMS", st["h2"]))
    story.append(
        Paragraph(
            "NHAI's <b>ATMS Policy Circular No. 11.53/2023</b> already mandates TMCS cameras every 1 km and "
            "VIDES incident detection every 10 km on major National Highway corridors. Kestrel deliberately "
            "targets the <b>unserved gap</b>: <b>non-ATMS State Highways, rural district blackspots, and "
            "legacy village/panchayat analog DVRs</b> — feeding alerts <i>into</i> existing 108/112/1033 "
            "and iRAD/eDAR systems instead of building a competing silo.",
            st["body"],
        )
    )

    story.append(
        Paragraph(
            "<b>Road Users Protected:</b> Kestrel is roadside and <b>vehicle-agnostic</b>. Unlike "
            "smartphone crash detection or luxury car eCall, it protects <b>two-wheeler riders, pedestrians, "
            "cyclists, auto-rickshaws, tractors, older vehicles, and victims whose phones are broken or "
            "flung away</b> — with zero hardware required inside the vehicle.",
            st["body"],
        )
    )

    story.append(
        figure_block(
            "01_problem_silent_rural_crash_gap.jpg",
            "Figure 1: Major NH corridors covered under NHAI ATMS Policy 11.53/2023 vs. silent, unmonitored State Highways and rural blackspots — India (36.3), Odisha (49.6), and Khurda (1,189 crashes / 374 deaths) 2024 context.",
            st,
            max_h=78 * mm,
        )
    )

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 3 — PROPOSED SOLUTION & SPLIT ARCHITECTURE
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 02", "Proposed Solution & Split Edge Architecture", st))

    story.append(
        Paragraph(
            "Just as a <b>kestrel</b> hovers attentively above open roads, Kestrel sits alongside an "
            "existing CCTV or village DVR as a compact two-stage retrofit node. Stage 1 is an always-on, "
            "ultra-low-power <b>ESP32-S3</b> pole trigger that continuously listens for road-crash acoustics, "
            "monitors pole shock/tilt, and gates wake-up alerts. Stage 2 is a secondary vision node "
            "(team-owned <b>Raspberry Pi 4</b> for the PoC, or a <b>Raspberry Pi Zero 2 W</b> in "
            "standalone field deployments) that manages the rolling 10-second RAM buffer, checks camera "
            "visibility, verifies stopped wreckage, blurs faces/number plates, and dispatches alerts.",
            st["body"],
        )
    )

    story.append(Paragraph("Why Split Stage 1 and Stage 2?", st["h2"]))
    story.append(
        Paragraph(
            "• <b>Avoids the bare-ESP32 myth:</b> A standalone ESP32/ESP32-CAM cannot decode H.264/H.265 "
            "RTSP CCTV streams or run reliable computer vision. Splitting sensing/triggering from video "
            "verification keeps the design realistic and power-efficient.",
            st["bullet"],
        )
    )
    story.append(
        Paragraph(
            "• <b>Bridges legacy analog DVRs cheaply:</b> Most rural panchayat and shopfront CCTVs use "
            "analog BNC DVRs, not modern IP cameras. A <b>Rs. 300–Rs. 600 HDMI-to-USB capture dongle</b> taps "
            "the DVR's existing HDMI-out straight into the vision node — no camera rip-and-replace required.",
            st["bullet"],
        )
    )
    story.append(
        Paragraph(
            "• <b>Unified Input Support:</b> Our working PoC supports RTSP IP camera URLs, USB/laptop "
            "webcams, DVR HDMI-to-USB dongles, local MP4+WAV replay, and 12 built-in procedural scenarios "
            "(zero copyrighted media bundled).",
            st["bullet"],
        )
    )

    story.append(
        figure_block(
            "02_hardware_node_under_5k.jpg",
            "Figure 2: Kestrel split retrofit architecture — Legacy CCTV/DVR via HDMI-to-USB dongle into Stage-2 vision node (RPi 4 owned / Pi Zero 2 W swap), paired with ESP32-S3 Stage-1 trigger, sensors, IN865 LoRa, and optional 4G LTE.",
            st,
            max_h=78 * mm,
        )
    )

    story.append(Paragraph("How Kestrel Evolved from Our August 2026 Proposal (EchoNet-X)", st["h2"]))
    evo_rows = [
        ["Acoustic Target", "Urban screams, crying & calls for help", "Road crashes: tire screech, impact crunch, glass shatter, silence drop + air-horn suppression"],
        ["RF Communication", "SX1278 (433 MHz — illegal for India IoT LoRa)", "SX1262 on WPC IN865 (865–868 MHz) Table II, 24-byte packet w/ CRC-16"],
        ["Night / Fog Fusion", "Strict AND-corroboration (blind if Vision = 0)", "Health-gated reliability fusion (0–100% visibility) → AUDIO_IMU_RESCUE"],
        ["Location Hardware", "Dedicated GPS module on every fixed pole", "Static flash-stored chainage + WGS84 lat/lon (saves Rs. 400–Rs. 700/pole)"],
        ["Triage Labels", "Green / Yellow / Red / Black (unsafe medical term)", "NORMAL → VERIFY → DISPATCH_108 → MULTI_UNIT_CRITICAL"],
        ["Audio Clipping", "Unaddressed dynamic-range saturation", "120 dB SPL INMP441 clipping guard flag + high-AOP field upgrade path"],
        ["Privacy Law", "Continuous monitoring w/ no privacy pipeline", "DPDP Rules 2025: RAM-only buffer, edge blur, SHA-256 seal, 1-yr audit log"],
        ["False Positives", "Single-frame cue without dwell validation", "10s pre/post buffer + stopped-wreckage dwell + Confirm/False-Alarm loop"],
    ]
    story.append(
        styled_table(
            ["Area", "August 2026 Proposal (EchoNet-X)", "Kestrel Upgrade (Dec 2026)"],
            evo_rows,
            [30 * mm, 64 * mm, CONTENT_W - 94 * mm],
            st,
        )
    )

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 4 — NOVELTY: NEVER GOES BLIND + ACOUSTIC CLIPPING GUARD
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 03", "Core Technical Novelty: Health-Gated Fusion & Acoustic Guard", st))

    story.append(
        Paragraph(
            "Conventional vision-only crash detection fails <b>silently</b> on Indian highways. A spider "
            "web, insect swarm on IR LEDs, monsoon downpour, oncoming truck high-beams, or a frozen RTSP "
            "stream reduces camera accuracy to near zero — while the dashboard still displays 'online'. "
            "Kestrel makes sensor blindness <b>explicit, measurable, and automatically compensated</b>.",
            st["body"],
        )
    )

    story.append(Paragraph("Why Do We Keep a Microphone on the Pole?", st["h2"]))
    story.append(
        Paragraph(
            "• <b>360° off-camera awareness:</b> Fixed cameras watch only one narrow cone. Sound travels "
            "around curves, parked trucks, rain sheets, and darkness — catching crashes even when visual "
            "visibility drops to 0%.",
            st["bullet"],
        )
    )
    story.append(
        Paragraph(
            "• <b>Milliwatt always-on wake-up:</b> Running computer vision 24/7 on solar/battery rural "
            "poles wastes power and heat. Lightweight acoustic monitoring triggers Stage-2 vision only "
            "when an anomaly occurs.",
            st["bullet"],
        )
    )
    story.append(
        Paragraph(
            "• <b>Cross-modal corroboration:</b> Sudden headlight flashes, shadows, or stalled buses "
            "fool cameras alone; requiring acoustic/IMU evidence sharply reduces nuisance alerts.",
            st["bullet"],
        )
    )

    story.append(Paragraph("Per-Frame Camera Health Score (0–100%) & Dynamic Reweighting", st["h2"]))
    health_rows = [
        ["Blur / Rain Defocus", "Sharpness drop via Laplacian variance", "Flags wet/dirty lenses & schedules maintenance heartbeat"],
        ["Headlight Bloom / Glare", "Percentage of saturated high-luma pixels", "Prevents false spikes & lowers Vision trust on high-beam washout"],
        ["Rain / Fog Haze", "Low contrast / compressed dynamic range", "Triggers DEGRADED_VISION and boosts Audio + IMU weights"],
        ["Night Blackout", "Very low scene luminance (prioritized over freeze)", "Switches to AUDIO_IMU_RESCUE instead of falsely blaming RTSP"],
        ["Frozen RTSP Feed", "Repeated frame perceptual hash streak", "Zeroes Vision weight & raises immediate offline-camera alert"],
        ["Pole Knockdown / Tilt", "MPU6050 >15° tilt telemetry flag", "Flags hit-on-pole / tamper even if lens now points at the sky"],
    ]
    story.append(
        styled_table(
            ["Failure Mode", "How Kestrel Measures It", "System Action"],
            health_rows,
            [36 * mm, 64 * mm, CONTENT_W - 100 * mm],
            st,
        )
    )
    story.append(Spacer(1, 3))

    story.append(
        figure_block(
            "03_health_gated_fusion.jpg",
            "Figure 3: Health-Gated Dynamic Fusion — daylight healthy operation (99% visibility, MULTIMODAL_BALANCED) vs. severe night/glare/fog/frozen degradation (12% visibility, AUDIO_IMU_RESCUE) plus the 120 dB SPL INMP441 clipping guard.",
            st,
            max_h=76 * mm,
        )
    )

    story.append(
        callout_box(
            "Overlooked Hardware Trap — Acoustic Clipping (INMP441 120 dB SPL AOP)",
            "Cheap digital I2S MEMS microphones like the INMP441 saturate (clip) at <b>120 dB SPL</b> peak. "
            "Close-range vehicle collisions, airbag deployments, glass shatter, and truck air horns easily hit "
            "<b>130–140 dB SPL</b>, destroying spectral features needed to separate a crash from a backfire. "
            "Kestrel explicitly flags clipped audio frames and shifts decision weight toward Vision "
            "(<i>VISION_LED_CLIPPED_AUDIO</i>). For post-pilot field units, we specify a higher-AOP sensor "
            "(e.g., Infineon <b>IM69D130</b>, 130 dB SPL) behind a hydrophobic ePTFE monsoon windscreen.",
            TINT_AMBER,
            AMBER,
            st,
        )
    )

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 5 — DWELL VERIFICATION & DPDP RULES 2025 PRIVACY
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 04", "False-Alarm Suppression & DPDP Rules 2025 Privacy", st))

    story.append(
        Paragraph(
            "Two problems kill real-world roadside AI deployments: <b>(1) operator fatigue from false "
            "alarms</b> (air horns, speed bumps, potholes, hard braking, stopped buses) and "
            "<b>(2) privacy & legal liability</b> from continuously streaming identifiable faces, "
            "license plates, and ambient public audio to remote servers. Kestrel solves both inside "
            "one edge pipeline.",
            st["body"],
        )
    )

    story.append(
        figure_block(
            "04_dwell_dpdp_privacy.jpg",
            "Figure 4: Four-stage verification and compliance pipeline — RAM-only 10s ring buffer, stopped-wreckage dwell gate, edge face/plate blur on exported clips only, and SHA-256 + 1-year hash-chained Rule 6 audit log.",
            st,
            max_h=78 * mm,
        )
    )

    story.append(Paragraph("Why May 13, 2027 (DPDP Rules 2025) Is a Strategic Differentiator", st["h2"]))
    story.append(
        Paragraph(
            "India's <b>DPDP Rules 2025</b> compliance deadline falls on <b>May 13, 2027</b> — just four "
            "months after the PanIIT Odisha Summit finale. While qualifying government/law-enforcement "
            "agencies may rely on statutory <b>Section 7</b> exemptions subject to legal counsel, "
            "<b>private and PPP highway/toll concessionaires do NOT receive automatic Section 7 "
            "exemption</b>. Privacy-by-default at the edge lets Kestrel deploy safely across both "
            "public and private corridors.",
            st["body"],
        )
    )

    dpdp_rows = [
        ["RAM-Only Continuous Buffer", "5s pre-event + 5s post-event held strictly in volatile memory", "Zero continuous raw video or ambient PCM audio written to disk"],
        ["Spectral Audio Minimization", "Local road-event feature extraction on edge", "No human conversations archived or uploaded to cloud servers"],
        ["Edge Face & Plate Blurring", "Applied automatically only on exported incident contact sheets", "Minimizes bystander & license-plate exposure on operator screens"],
        ["SHA-256 Evidence Seal", "Hash computed over exported JPEG bytes + canonical manifest", "Detects tampering for insurance, police, or iRAD/eDAR review"],
        ["Purpose & TTL Metadata", "Tags every export with EMERGENCY_CRASH_DISPATCH_108_112 + TTL", "Supports automated purge policy (cron daemon planned post-pilot)"],
        ["Rule 6 Immutable Audit Log", "Append-only JSONL with monotonic seq, prev_hash & entry_hash", "1-year access/audit retention metadata + instant chain verifier"],
    ]
    story.append(
        styled_table(
            ["Privacy / Security Control", "How It Works in Kestrel", "Compliance Benefit"],
            dpdp_rows,
            [42 * mm, 67 * mm, CONTENT_W - 109 * mm],
            st,
        )
    )
    story.append(Spacer(1, 5))

    story.append(
        callout_box(
            "Honest Privacy Disclosure",
            "Our current Python PoC uses an offline heuristic ROI detector for face/plate blurring because "
            "<i>opencv-python-headless 5.0.0</i> omits bundled Haar XML cascades; production units will "
            "swap in a quantized local ONNX face/plate detector. Similarly, manifest TTL metadata is written "
            "today, while an automated systemd purge daemon + WORM backup for the 1-year Rule 6 log belong "
            "to the production hardening phase. This document describes technical safeguards, not legal advice.",
            TINT_BLUE,
            SKY,
            st,
        )
    )

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 6 — GOLDEN-HOUR DISPATCH, TRAUMA CARD & COMPETITOR COMPARISON
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 05", "Golden-Hour Dispatch, Trauma Readiness & Differentiation", st))

    story.append(
        Paragraph(
            "Detecting a crash is useless if the alert cannot reach responders during rural cellular "
            "outages or forces dispatchers to interpret confusing severity labels. Kestrel replaces "
            "the medical-unsafe <i>Black</i> label from our August 2026 draft (in START triage, "
            "<b>BLACK = deceased/expectant</b>) with clear operational tiers: "
            "<b>NORMAL → VERIFY → DISPATCH_108 → MULTI_UNIT_CRITICAL</b>.",
            st["body"],
        )
    )

    story.append(
        figure_block(
            "05_golden_hour_dispatch.jpg",
            "Figure 5: Actionable 4-tier dispatch bar, compact 24-byte WPC IN865 LoRa dead-zone packet (CRC-16 + store-and-forward queue), iRAD/eDAR-ready alert with Confirm/False-Alarm feedback, and Golden-Hour Trauma Center vs. PHC card.",
            st,
            max_h=78 * mm,
        )
    )

    story.append(Paragraph("Zero-Silo Responder Integration", st["h2"]))
    story.append(
        Paragraph(
            "• <b>24-Byte IN865 LoRa Packet (Dead-Zone Relay):</b> Packs protocol version, health/clipping/"
            "dwell flags, node ID, sequence ID, UTC epoch, signed coordinates (~0.11 m resolution), dispatch "
            "tier + confidence, visibility score, anomaly bitmask, peak IMU g, dwell seconds, and CRC-16-CCITT "
            "— backed by a lossless offline store-and-forward queue when the link drops.",
            st["bullet"],
        )
    )
    story.append(
        Paragraph(
            "• <b>108 / 112 / 1033 &amp; iRAD/eDAR Draft JSON:</b> Structured incident payload includes "
            "chainage, degraded-vision flag, blurred snapshot hash, and operator <b>Confirm / False-Alarm</b> "
            "feedback (logged as labeled hard negatives for iterative retraining).",
            st["bullet"],
        )
    )
    story.append(
        Paragraph(
            "• <b>Golden-Hour Trauma Center vs. PHC Card:</b> Offline Odisha/Khurda district facility seed "
            "computes Haversine × tortuosity distance and estimated ambulance ETA under clear, night, and rain "
            "conditions. Live hospital bed/CT/ICU counts are <b>not connected</b> and are explicitly flagged "
            "for live 108 dispatcher verification.",
            st["bullet"],
        )
    )

    story.append(Paragraph("How Kestrel Differs from Existing Systems", st["h2"]))
    comp_rows = [
        ["NHAI ATMS / VIDES", "High corridor cost; focused on major NHs (Circular 11.53/2023)", "≤Rs. 5,000 retrofit for non-ATMS SHs, rural blackspots & legacy DVRs; feeds into 1033/iRAD"],
        ["eCall / Phone Crash Detection", "Requires newer cars or intact smartphones; misses 2W, tractors & pedestrians", "Roadside & vehicle-agnostic — protects every road user with zero in-vehicle hardware"],
        ["Vision-Only CCTV + YOLO", "Fails silently at night, glare, rain & frozen feeds; high false-alarm fatigue", "0–100% Camera Health score + Audio/IMU rescue + 10s dwell check + 120 dB clipping guard"],
        ["Cloud-Streaming Smart CCTV", "Heavy 4G/fiber cost; dies in dead zones; DPDP exposure on raw feeds", "24-byte IN865 LoRa fallback + RAM-only raw streams + edge blur + Rule 6 1-yr audit log"],
    ]
    story.append(
        styled_table(
            ["Existing Approach", "Key Gap / Blind Spot", "How Kestrel Varies"],
            comp_rows,
            [39 * mm, 64 * mm, CONTENT_W - 103 * mm],
            st,
        )
    )

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 7 — HARDWARE COMPONENTS BOM (UNDER Rs. 5,000 INR)
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 06", "Required Components & Field-Node BOM (Under Rs. 5,000 INR)", st))

    story.append(
        Paragraph(
            "Kestrel is designed from the ground up to stay affordable for district-level blackspot "
            "retrofits. The table below lists every component required for the <b>Stage-1 pole trigger</b>, "
            "the <b>optional analog-DVR and cellular add-ons</b>, and the <b>Stage-2 vision node</b> "
            "(using existing team-owned Raspberry Pi 4 hardware for the PoC, or a Pi Zero 2 W for standalone "
            "field rollout). <i>Note: Radio, GSM, IMU, and mmWave modules are simulated in the Dec 26 PoC "
            "software; physical assembly follows the Dec 28 shortlist.</i>",
            st["body"],
        )
    )

    bom_rows = [
        ["ESP32-S3 (N8R8 / N16R8)", "Primary Stage-1 pole MCU (always-on audio DSP, IMU, radar gating & LoRa)", "Rs. 550–Rs. 850", "8 MB PSRAM supports local audio ring buffer & watchdog"],
        ["INMP441 I2S MEMS Mic", "Road-crash acoustic bench proxy (screech, crunch, glass, silence drop)", "Rs. 180–Rs. 300", "AOP ≈ 120 dB SPL — clips on close crashes! Field upgrade: IM69D130 (130 dB SPL) + windscreen"],
        ["MPU6050 6-Axis IMU", "Pole impact shock & >15° tilt / knockdown tamper alert", "Rs. 120–Rs. 200", "Rigid bracket mount + vibration damping against passing heavy trucks"],
        ["HLK-LD2410 (24 GHz)", "Short-range (~5–6 m) stopped-object presence proxy in pitch dark / fog", "Rs. 350–Rs. 500", "Bench/single-lane proxy; wider 4-lane NHs need longer-range radar"],
        ["SX1262 LoRa (IN865)", "Long-range dead-zone alert relay (replaces illegal 433 MHz SX1278)", "Rs. 550–Rs. 800 bare\nRs. 650–Rs. 1,100 brk.", "WPC G.S.R. 853(E) Table II: 865–868 MHz, 500 mW e.r.p. w/ APC, ≤200 kHz BW, Saral Sanchar ETA"],
        ["A7670C 4G Cat-1 LTE (Opt.)", "Direct cellular upload for iRAD JSON & blurred evidence clip", "Rs. 500–Rs. 700 bare\nRs. 1,500–Rs. 2,200 bd.", "Mandatory 3A buck + 1000 µF bulk cap (2A–2.8A TX bursts!). A7670C-LANS omits GNSS"],
        ["HDMI-to-USB Dongle (Opt.)", "Taps existing village/panchayat DVR HDMI-out (no camera replacement)", "Rs. 300–Rs. 600", "Alternative: BNC-to-USB box (Rs. 1,200–Rs. 3,000) if DVR lacks HDMI"],
        ["Enclosure, Buck, Caps, Surge", "IP65 weatherproof box, TVS surge protection, windscreen, mounts", "Rs. 650–Rs. 950", "Protect 12V solar/mains rural rails against monsoon surges"],
        ["Stage-1 Total (w/o LTE)", "ESP32-S3 + Mic + IMU + Radar + SX1262 + Enclosure/Power", "Rs. 2,500–Rs. 3,900", "Comfortably under Rs. 5,000 INR budget"],
        ["Stage-1 Total (w/ LTE + DVR)", "Careful bare-module sourcing keeps total ≤ Rs. 5,000", "Rs. 4,300–Rs. 5,900", "Drop optional radar/dongle or use bare modules to hold ≤ Rs. 5,000"],
        ["Raspberry Pi 4 (Secondary)", "Stage-2 PoC vision node: 10s RAM buffer, dwell, DPDP blur, web UI", "Rs. 0 (Owned)", "Team-owned existing hardware; standalone field swap: Pi Zero 2 W (~Rs. 1,999)"],
        ["Fixed-Pole GPS Module", "REMOVED — not needed on a stationary highway pole", "Rs. 0 (Saved)", "Static chainage + lat/lon stored in flash once (saves Rs. 400–Rs. 700)"],
    ]
    story.append(
        styled_table(
            ["Component", "Role in Kestrel", "Est. Price (INR)", "Critical Engineering / Compliance Caveat"],
            bom_rows,
            [38 * mm, 48 * mm, 26 * mm, CONTENT_W - 112 * mm],
            st,
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("Critical Power, RF & Field-Wiring Checklist", st["h2"]))
    wiring_points = [
        "<b>Prevent A7670C brownouts on Jio/Airtel LTE:</b> Never power the modem from the ESP32-S3 pin. Feed it from a dedicated <b>3A buck converter</b> with a <b>1000 µF low-ESR electrolytic + 100 nF ceramic cap</b> placed right across VBAT/GND (&lt;1 cm leads) to survive 2A–2.8A TX bursts.",
        "<b>Verify GNSS suffix before buying:</b> Many cheap <i>A7670C-LANS</i> boards omit onboard GNSS. Because Kestrel stores static coordinates in flash, GNSS is unnecessary on fixed poles — only pay for it if building a mobile unit.",
        "<b>Protect the SX1262 PA &amp; comply with WPC law:</b> Never transmit without an <b>865–868 MHz tuned antenna</b> attached. Operate strictly under <b>WPC G.S.R. 853(E) Table II</b> (500 mW e.r.p. with APC, ≤200 kHz channel bandwidth, Saral Sanchar ETA self-declaration).",
        "<b>Avoid common rural power killers:</b> Rural 12V mains/solar rails spike frequently; pair the buck converter with TVS diodes, a small UPS/LiFePO4 buffer for brownouts, and common ground across all modules.",
        "<b>Monsoon-proof audio input:</b> Mount the microphone downward behind an acoustic foam windscreen / hydrophobic ePTFE membrane so rain droplets and wind rumble don't trigger constant false impacts.",
    ]
    for pt in wiring_points:
        story.append(Paragraph(f"• {pt}", st["bullet"]))

    story.append(Spacer(1, 4))
    story.append(
        callout_box(
            "Why We Skipped Luckfox Pico & MaixCAM for This Build",
            "Budget NPU boards like <b>Luckfox Pico Max (RV1106)</b> only provide hardware H.264/H.265 "
            "<i>encoding</i> — they lack hardware video <i>decoding</i> needed for external RTSP CCTV feeds. "
            "Meanwhile, <b>Sipeed MaixCAM</b> (~Rs. 8,200–Rs. 9,000) exceeds our Rs. 5,000 budget. Our split "
            "<b>ESP32-S3 + RPi 4 / Pi Zero 2 W</b> architecture matches real highway CCTV requirements cleanly.",
            TINT_GREEN,
            EMERALD,
            st,
        )
    )

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 8 — HONEST EVALUATION, FAILURE MODES & ROUND 1 READINESS
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 07", "Honest Evaluation, Failure Matrix & Readiness Self-Audit", st))

    story.append(
        Paragraph(
            "Following the hackathon's <b>Report Results Honestly</b> rule, we separate what runs live "
            "today from what is simulated, publish measured results from our reproducible benchmark, and "
            "disclose every condition where Kestrel can fail — without inflating accuracy claims.",
            st["body"],
        )
    )

    status_rows = [
        ["Camera Health (0–100%), Motion/Dwell & Health-Gated Fusion", "LIVE (Software)", "CPU-only OpenCV pipeline; zero GPU or PyTorch needed"],
        ["Road Audio Classifier + 120 dB SPL Clipping Guard", "LIVE (DSP_HEURISTIC)", "NumPy spectral classifier; neural MIVIA/AudioSet hook ready"],
        ["10s RAM-Only Buffer, DPDP Blur, SHA-256 & 1-Yr Audit Chain", "LIVE (Software)", "OFFLINE_HEURISTIC blur fallback (OpenCV 5.0 omits Haar XMLs)"],
        ["iRAD JSON, 24-Byte IN865 Packet & Lossless Queue", "LIVE Logic / SIMULATED TX", "Packet bytes & CRC-16 real; physical RF/LTE/ESP32 simulated"],
        ["Trauma Center vs. PHC Golden-Hour Card", "LIVE Ranking / OFFLINE SEED", "Illustrative Khurda seed; live bed/ICU/CT API NOT connected"],
    ]
    story.append(
        styled_table(
            ["Subsystem", "Dec 26 PoC Status", "Honest Scope Note"],
            status_rows,
            [62 * mm, 36 * mm, CONTENT_W - 98 * mm],
            st,
        )
    )
    story.append(Spacer(1, 4))

    story.append(Paragraph("Measured Synthetic Benchmark (60 Runs • 4,800 Frames • 20/20 Tests Pass)", st["h2"]))
    story.append(
        Paragraph(
            "Across 12 procedural scenarios × 5 seeds: mean CPU latency <b>10.11 ms/frame</b> (p95 "
            "<b>18.16 ms</b>, well inside the 100 ms budget for 10 FPS) and peak Python memory allocation "
            "<b>35.22 MB</b> (including the RAM-only 10-second ring buffer). While both operating thresholds "
            "achieved 1.000 Precision / Recall on clean synthetic scenes, <b>real Odisha NH-16/SH footage "
            "will score lower</b> — synthetic scenes are dramatically cleaner than real monsoon traffic.",
            st["body"],
        )
    )

    story.append(Paragraph("Where It Fails (Disclosed Limitations)", st["h2"]))
    fail_points = [
        "<b>Real-world acoustic confounders:</b> Without a fine-tuned neural checkpoint (MIVIA-AED-ROAD / AudioSet), the built-in heuristic DSP can confuse truck jake-brakes, sheet-metal bangs, firecrackers, or close thunder with impacts.",
        "<b>Thin pothole/bump margin:</b> In our benchmark, <i>hard_neg_pothole_bump</i> scored <b>0.349</b> (only 0.011 below the 0.36 VERIFY threshold) because empty road after vehicle exit still looks stationary without a real object tracker (YOLOv8n + ByteTrack planned).",
        "<b>Audio-only without IMU in blackout:</b> When the camera is completely blind and no IMU shock fires, Audio alone stays below MULTI_UNIT_CRITICAL (raising VERIFY or DISPATCH_108 rather than multi-unit dispatch). Only corroborated Audio + IMU triggers full rescue escalation.",
        "<b>Heuristic DPDP blurring &amp; no live hospital API:</b> Oblique faces and small dark/wet motorcycle plates may be missed by contour heuristics; live hospital bed/CT availability is not connected yet.",
    ]
    for fp in fail_points:
        story.append(Paragraph(f"• {fp}", st["bullet"]))

    story.append(
        figure_block(
            "06_round1_shortlist_odds.jpg",
            "Figure 6: Honest internal Round 1 readiness self-audit (Dec 28 shortlist) — showing how pairing this Idea PDF, 10-slide Pitch Deck, live RPi 4 demo video, and 5–10 real road-clip tests moves readiness from ~30% (repo only) to ~60% (55–65%).",
            st,
            max_h=70 * mm,
        )
    )

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════
    # PAGE 9 — DEPLOYMENT, ROADMAP, TEAM & CREDITS
    # ═══════════════════════════════════════════════════════════════════════
    story.extend(section_header("Section 08", "Real-World Deployment, Post-Pilot Plan, Team & Credits", st))

    story.append(Paragraph("Dual-Track Post-Pilot Ownership & Maintenance", st["h2"]))
    own_rows = [
        [
            "Public Track",
            "District Road Safety Committee, Odisha Police outposts & Commerce & Transport Dept",
            "Retrofits non-ATMS State Highways & legacy panchayat DVRs; aligns with CoERS–Odisha 5E MoU & 108/112/iRAD workflows.",
        ],
        [
            "Private / PPP Track",
            "Highway, industrial corridor & toll concessionaires",
            "Addresses urgent May 13, 2027 DPDP Rules 2025 liability (no automatic Sec. 7 sovereign exemption) with privacy-by-default alerts.",
        ],
        [
            "Ongoing Maintenance",
            "Local O&M crews / district IT cell",
            "Automated camera-health heartbeat flags exact dirty, tilted, darkened, or offline poles — eliminating silent blind-camera downtime.",
        ],
    ]
    story.append(
        styled_table(
            ["Deployment Track", "Target Owner / Operator", "Operational Value & Sustainability"],
            own_rows,
            [32 * mm, 56 * mm, CONTENT_W - 88 * mm],
            st,
        )
    )
    story.append(Spacer(1, 5))

    story.append(Paragraph("Execution Roadmap (Dec 2026 → Pilot 2027)", st["h2"]))
    road_rows = [
        ["Dec 23–26, 2026", "Submission Phase", "Complete Idea PDF, ≤10-slide Pitch Deck, RPi 4 dashboard demo video (≤2 min) & honest test on 5–10 public road clips."],
        ["Dec 28, 2026 – Jan 9, 2027", "Shortlist → Final Pitch", "Assemble ESP32-S3 + INMP441 + MPU6050 + SX1262 IN865 + HLK-LD2410 bench prototype & profile live RPi 4 thermals/FPS."],
        ["Q1–Q2 2027", "AI & Privacy Hardening", "Fine-tune neural audio model on MIVIA/AudioSet; add YOLOv8n + ByteTrack dwell & ONNX face/plate blur; automated TTL purge daemon."],
        ["Mid 2027+", "District Pilot (Odisha)", "100+ hr shadow soak test on 3–5 Khurda/SH blackspot DVRs; formally evaluate 108/112/iRAD API integration & Saral Sanchar ETA."],
    ]
    story.append(
        styled_table(
            ["Timeline", "Milestone", "Key Deliverable"],
            road_rows,
            [36 * mm, 38 * mm, CONTENT_W - 74 * mm],
            st,
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("Team Members & Roles", st["h2"]))
    team_rows = [
        ["Girish M", "Embedded Engineer & IoT Engineer", "ESP32-S3 firmware, sensor interfacing (INMP441, MPU6050, LD2410), power/brownout design & SX1262 IN865 LoRa integration."],
        ["Arun Kumar PV", "Embedded Engineer & IoT Engineer", "Hardware architecture, legacy DVR HDMI-to-USB integration, enclosure weatherproofing, field wiring & hardware-in-loop testing."],
        ["Mrityun Jay G", "Embedded Engineer & IoT Engineer", "IoT telemetry framing, Raspberry Pi 4 secondary edge setup, watchdog reliability, WPC IN865 compliance & hardware BOM validation."],
        [
            "Abishek Mathivanan",
            "ML Trainer, ML Tester, AI Engineer, Frontend Developer, Backend Developer, Vibe-Coder, Marketing Analyst & Entrepreneur",
            "End-to-end software pipeline, audio/vision fusion & evaluation, FastAPI backend & web dashboard, DPDP compliance design, pitch strategy & go-to-market analysis.",
        ],
    ]
    story.append(
        styled_table(
            ["Team Member", "Role(s)", "Primary Ownership"],
            team_rows,
            [33 * mm, 56 * mm, CONTENT_W - 89 * mm],
            st,
        )
    )
    story.append(Spacer(1, 6))

    story.append(Paragraph("Datasets, Policy Sources & Open-Source Credits", st["h2"]))
    credits = [
        "<b>Road Safety Statistics &amp; Policy:</b> MoRTH <i>Road Accidents in India 2024</i> (cited per Hackathon brief); Odisha Commerce &amp; Transport Dept 2024 summary (12,375 accidents, 6,142 deaths, Khurda 1,189 / 374 deaths); CoERS (IIT Madras) – Government of Odisha MoU (23 December 2024); NHAI ATMS Policy Circular No. 11.53/2023.",
        "<b>Regulatory &amp; Compliance References:</b> Digital Personal Data Protection (DPDP) Act 2023 &amp; DPDP Rules 2025 (May 13, 2027 enforcement timeline); WPC Notification G.S.R. 853(E) (865–868 MHz Table II SRD limits &amp; Saral Sanchar ETA).",
        "<b>External Datasets Credited (Zero Raw Media Bundled in Repo):</b> DoTA (<i>Detection of Traffic Anomaly</i>), IDD (<i>India Driving Dataset</i>, IIIT Hyderabad), MIVIA-AED-ROAD (MIVIA Lab), and Google AudioSet (CC BY 4.0 annotations).",
        "<b>Open-Source Software Stack:</b> Python, NumPy, SciPy, OpenCV (headless), FastAPI, Uvicorn, Pydantic, PyYAML, Pillow, and ReportLab (PDF generation).",
        "<b>Original Concept Evolution:</b> Built upon our team's prior August 2026 <i>EchoNet-X</i> submission (Team Tech_Doomz), refactored completely for Indian highway emergency care (Theme 3).",
    ]
    for c in credits:
        story.append(Paragraph(f"• {c}", st["bullet"]))

    story.append(Spacer(1, 10))
    closing = Table(
        [
            [
                Paragraph(
                    "<b>KESTREL</b> — <i>Like a kestrel over the highway, it sees when it can, "
                    "hears when it can't, and calls 108 before the Golden Hour runs out.</i>",
                    st["small_light"],
                )
            ]
        ],
        colWidths=[CONTENT_W],
    )
    closing.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LINEBEFORE", (0, 0), (0, -1), 4, AMBER_BRIGHT),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(closing)

    doc.build(story, onFirstPage=draw_cover_bg, onLaterPages=draw_inner_page)
    return OUT_PDF


if __name__ == "__main__":
    out = build_pdf()
    print(f"Generated {out} ({out.stat().st_size:,} bytes)")
