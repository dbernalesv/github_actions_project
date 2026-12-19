"""Generate both reports from the same Snyk Code SARIF results."""
import json
import re
import sys
from collections import Counter
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer

LEVELS = {"error": "Alta", "warning": "Media", "note": "Baja"}
HEADERS = ("Severidad", "Hallazgo", "Archivo", "Línea")
def status_message(status):
    if status == "pass":
        return "Aprobado · Sin hallazgos de severidad alta"
    if status == "high":
        return "Fallido · Se detectaron hallazgos de severidad alta"
    return "Análisis incompleto · Revisa el registro de Snyk Code"


def scan(path, code):
    if code not in ("0", "1"):
        return "error", []
    if code == "0" and not path.exists():
        return "pass", []
    rows = []
    try:
        runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
        if not runs:
            return "error", []
        for run in runs:
            for item in run["results"]:
                level = LEVELS[item["level"]]
                message = item.get("message", {}).get("text") or item.get("ruleId") or "-"
                loc = (item.get("locations") or [{}])[0].get("physicalLocation", {})
                file = loc.get("artifactLocation", {}).get("uri", "-")
                line = loc.get("region", {}).get("startLine", "-")
                rows.append((level, " ".join(message.split()), str(file), str(line)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return "error", []
    if bool(rows) != (code == "1"):
        return "error", []
    rows.sort(key=lambda row: list(LEVELS.values()).index(row[0]))
    return ("high" if rows and rows[0][0] == "Alta" else "pass"), rows


def markdown(value):
    return re.sub(r"([\\|\x60*_\[\]~])", r"\\\1", escape(" ".join(value.split())))


def summary(meta, status, counts, rows):
    text = f"\n{meta}\n\n**{status_message(status)}**\n\n"
    if status == "error":
        return text
    text += "| Alta | Media | Baja | Total |\n|---:|---:|---:|---:|\n"
    text += "| " + " | ".join(counts) + " |\n\n"
    if not rows:
        return text + "Sin hallazgos.\n"
    text += "| " + " | ".join(HEADERS) + " |\n|---|---|---|---:|\n"
    size = len(text.encode())
    lines = [text]
    for row in rows:
        line = "| " + " | ".join(map(markdown, row)) + " |\n"
        size += len(line.encode())
        if size > 980_000:
            lines.append("\nEl detalle completo está en el PDF.\n")
            break
        lines.append(line)
    return "".join(lines)


def pdf(path, meta, status, counts, rows):
    navy = "#142C46"
    if status == "pass":
        accent = "#007366"
    elif status == "high":
        accent = "#B42438"
    else:
        accent = "#975307"

    def label(value, size=9, color=navy, bold=False):
        style = ParagraphStyle("text", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size * 1.35, textColor=colors.HexColor(color))
        return Paragraph(escape(value), style)

    def table(headers, data, widths):
        cells = [[label(v, 9, "#FFFFFF", True) for v in headers]]
        cells.extend([label(v) for v in row] for row in data)
        return LongTable(cells, colWidths=widths, repeatRows=1, splitInRow=1, style=[
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(navy)),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#EDF4F8"), colors.white]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(A4[0] - 42, 26, f"Snyk Code   /   {doc.page}")

    doc = SimpleDocTemplate(str(path), pagesize=A4, title="Snyk Code - Security Report",
                            leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=42)
    story = [label("SNYK CODE   /   GITHUB ACTIONS", 10, "#007366", True),
             label("Informe de seguridad", 24, navy, True), label(meta), Spacer(1, 18),
             label(status_message(status), 13, accent, True), Spacer(1, 14)]
    if status != "error":
        story.extend([table(("Alta", "Media", "Baja", "Total"), [counts], [127]*4),
                      Spacer(1, 20), label("Hallazgos del proyecto", 14, navy, True), Spacer(1, 8),
                      table(HEADERS, rows, [68, 224, 170, 46]) if rows else label("Sin hallazgos.")])
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def main():
    code, pr_number, head_sha, repository, reporter_sha = sys.argv[1:]
    meta = f"{repository} · PR #{pr_number} · {head_sha[:12]} · Generador main {reporter_sha[:12]}"
    status, rows = scan(Path("snyk-code.sarif"), code)
    totals = Counter(row[0] for row in rows)
    counts = [str(totals[level]) for level in LEVELS.values()] + [str(len(rows))]
    print(summary(meta, status, counts, rows))
    pdf(Path("snyk-code-report.pdf"), meta, status, counts, rows)
    Path(".snyk-code-report-status").write_text(status, encoding="ascii")


if __name__ == "__main__":
    main()
