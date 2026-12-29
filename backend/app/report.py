"""PDF report for one analysed document."""
import io
from collections import Counter
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

LABELS = {
    "vague_term": "Vague term", "weak_modal": "Weak modal", "open_ended": "Open-ended", "no_measurable_value": "No measurable value",
    "compound": "Compound", "passive_no_actor": "Passive, no actor", "ambiguous_pronoun": "Ambiguous pronoun",
    "comparative_no_baseline": "No baseline", "absolute_claim": "Absolute claim", "placeholder": "Placeholder",
    "escape_clause": "Escape clause", "over_long": "Over-long", "conflict": "Conflict", "not_testable": "Not testable",
}


def _highlight(text: str, defects: list[dict]) -> str:
    out, pos = "", 0
    for d in sorted(defects, key=lambda d: d["span"][0]):
        s, e = d["span"]
        if s < pos or (s == 0 and e == len(text)):
            continue
        out += escape(text[pos:s]) + f'<font backColor="#fde68a">{escape(text[s:e])}</font>'
        pos = e
    return out + escape(text[pos:])


def build_pdf(doc: dict) -> bytes:
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"ReqLint report - {doc['name']}")
    ss = getSampleStyleSheet()
    small = ParagraphStyle("small", parent=ss["BodyText"], fontSize=9, leading=12, textColor=colors.HexColor("#475569"))
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=10, leading=14)
    story = [Paragraph("ReqLint report", ss["Title"]), Paragraph(escape(doc["name"]), ss["Heading3"])]

    active = [(r, d) for r in doc["requirements"] for d in r["defects"] if d["status"] != "dismissed"]
    story.append(Paragraph(f"Quality score: <b>{doc['score']}/100</b> &nbsp;|&nbsp; {len(doc['requirements'])} requirements "
                           f"&nbsp;|&nbsp; {len(active)} open issues &nbsp;|&nbsp; mode: {doc['mode']}", body))
    for n in doc.get("notes") or []:
        story.append(Paragraph("Note: " + escape(n), small))
    story.append(Spacer(1, 6 * mm))

    counts = Counter(d["type"] for _, d in active)
    if counts:
        rows = [["Issue type", "Count"]] + [[LABELS.get(t, t), str(c)] for t, c in counts.most_common()]
        t = Table(rows, colWidths=[90 * mm, 25 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
        story += [t, Spacer(1, 6 * mm)]

    story.append(Paragraph("Requirements with issues", ss["Heading2"]))
    flagged = [r for r in doc["requirements"] if any(d["status"] != "dismissed" for d in r["defects"])]
    if not flagged:
        story.append(Paragraph("No issues found.", body))
    for r in flagged:
        live = [d for d in r["defects"] if d["status"] != "dismissed"]
        story.append(Paragraph(f"<b>{escape(r['label'])}</b> &nbsp; (score {r['score']})", body))
        story.append(Paragraph(_highlight(r["text"], live), body))
        for d in live:
            line = f"&bull; <b>{escape(LABELS.get(d['type'], d['type']))}</b>: {escape(d['message'])}"
            if d["suggestion"] and d["type"] != "not_testable":
                line += f" <i>Fix: {escape(d['suggestion'])}</i>"
            story.append(Paragraph(line, small))
        if r.get("rewrite"):
            story.append(Paragraph("<b>Suggested rewrite:</b> " + escape(r["rewrite"]), small))
        story.append(Spacer(1, 4 * mm))
    pdf.build(story)
    return buf.getvalue()
