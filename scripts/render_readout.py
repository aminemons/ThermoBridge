"""Rebuild the v6 profile figure from verified rows and typeset the Markdown report."""

import csv
import io
import re
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Table,
    TableStyle,
)

BASE = Path(__file__).resolve().parents[1] / "reports/rtl_study_v6"
INK = "#16354A"
BLUE = "#0072B2"
WIDTH = 465


def profile_plot():
    with BASE.with_suffix(".csv").open() as stream:
        rows = list(csv.DictReader(stream))
    names = [
        "Nominal",
        "Cold ambient",
        "Hot ambient",
        "Low thermal resistance",
        "High thermal resistance",
        "Low heat capacity",
        "High heat capacity",
        "Low heater resistance",
        "High heater resistance",
        "Low TCR",
        "High TCR",
        "Gain error (−)",
        "Gain error (+)",
        "Offset (−)",
        "Offset (+)",
        "Noise",
        "Two-sample delay",
        "Combined A",
        "Combined B",
        "Combined C",
    ]
    fig, ax = plt.subplots(figsize=(8, 6.9))
    ax.set(xlim=(-4.4, 8.4), ylim=(20, -2))
    ax.set_axis_off()
    for i, label in enumerate(names):
        profile = f"E{i + 1:02}"
        ax.text(
            -4.35, i + 0.5, profile + "   " + label, va="center", size=9.5, color=INK
        )
        for j, mv in enumerate(["150", "180"]):
            start = j * 4.35
            if i == 0:
                ax.text(
                    start + 2,
                    -1.45,
                    f"{int(mv) / 1000:.2f} V",
                    ha="center",
                    color=INK,
                    weight="bold",
                    size=12,
                )
            for k, arm in enumerate(["C1", "C2", "C3", "C4"]):
                x = start + k
                if i == 0:
                    ax.text(
                        x + 0.5,
                        -0.35,
                        arm,
                        ha="center",
                        color=INK,
                        weight="bold",
                        size=10,
                    )
                cases = [
                    r
                    for r in rows
                    if r["mv"] == mv
                    and r["arm"] == arm
                    and r["profile"].startswith(profile)
                ]
                n = len(cases)
                ok = sum(r["passed"] == "True" for r in cases)
                fill = BLUE if ok == n else "#E4F1F9" if ok else "#F8EAE0"
                ax.add_patch(Rectangle((x, i), 0.97, 0.94, color=fill, lw=0))
                ax.text(
                    x + 0.49,
                    i + 0.5,
                    f"{ok}/{n}",
                    ha="center",
                    va="center",
                    size=9.5,
                    color="white" if ok == n else INK,
                )
    fig.subplots_adjust(0, 0, 1, 1)
    matplotlib.rcParams["svg.hashsalt"] = "v6"
    svg = BASE.with_name(BASE.name + "_figure.svg")
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(re.sub(r"[ \t]+$", "", svg.read_text(), flags=re.MULTILINE))
    image = io.BytesIO()
    fig.savefig(image, format="png", dpi=240)
    image.seek(0)
    plt.close(fig)
    return Image(image, width=WIDTH, height=WIDTH * 6.9 / 8)


def header(canvas, doc):
    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(colors.HexColor(INK))
    canvas.drawString(
        65,
        801,
        "ThermoBridge   /   RTL readout study"
        if doc.title == "ThermoBridge v6 readout study"
        else doc.title,
    )
    canvas.drawRightString(530, 801, str(doc.page))
    canvas.setStrokeColor(colors.HexColor("#A3B1B9"))
    canvas.line(65, 794, 530, 794)


def render(base=BASE, figure=None, report_title="ThermoBridge v6 readout study"):
    if figure is None:
        figure = profile_plot()
    doc = SimpleDocTemplate(
        str(base.with_suffix(".pdf")),
        pagesize=A4,
        leftMargin=59,
        rightMargin=59,
        topMargin=58,
        bottomMargin=48,
        title=report_title,
    )
    story = []
    for block in base.with_suffix(".md").read_text().strip().split("\n\n"):
        if block.startswith("<!-- page"):
            story.append(PageBreak())
        elif block.startswith("!["):
            story.append(figure)
        elif block.startswith("|"):
            rows = [
                [v.strip() for v in line.strip("|").split("|")]
                for line in block.splitlines()
            ]
            del rows[1]
            story.append(
                Table(
                    rows,
                    hAlign="CENTER",
                    spaceAfter=10,
                    style=TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                            (
                                "ROWBACKGROUNDS",
                                (0, 1),
                                (-1, -1),
                                [colors.HexColor("#F1F6F8"), colors.white],
                            ),
                            ("LINEBELOW", (0, -1), (-1, -1), 0.6, colors.HexColor(INK)),
                        ]
                    ),
                )
            )
        else:
            title, heading = block.startswith("# "), block.startswith("## ")
            caption = block.startswith(("Table ", "Figure "))
            size = 22 if title else 14 if heading else 10 if caption else 11.5
            style = ParagraphStyle(
                "text",
                fontName="Times-Bold" if title or heading else "Times-Roman",
                fontSize=size,
                leading=size * 1.25,
                textColor=colors.HexColor(INK if title or heading else "#1A242E"),
                spaceAfter=8,
                spaceBefore=5 if heading or caption else 0,
            )
            content = escape(block.lstrip("# "))
            content = re.sub(
                r"\[([^]]+)\]\(([^)]+)\)",
                r'<a href="\2" color="#0072B2">\1</a>',
                content,
            )
            story.append(Paragraph(content, style))
    doc.build(story, onFirstPage=header, onLaterPages=header)


if __name__ == "__main__":
    render()
