"""Report rendering: Markdown, styled HTML, PDF (ReportLab) and CSV export."""
from __future__ import annotations

import csv
import html
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..core.config import get_settings

settings = get_settings()


def render_report(
    *,
    report_id: str,
    title: str,
    dataset_name: str,
    profile: dict[str, Any],
    request: str,
    findings: list[dict[str, Any]],
    charts: list[dict[str, Any]],
    tables: list[dict[str, Any]],
    plan: list[dict[str, Any]],
    trace: list[dict[str, Any]],
    provider: str,
    limitations: list[str],
) -> dict[str, str]:
    out_dir = settings.data_dir / "reports" / report_id
    out_dir.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    md = _markdown(title, dataset_name, profile, request, findings, charts, plan, provider, limitations, generated)
    (out_dir / "report.md").write_text(md, encoding="utf-8")

    html_doc = _html(title, dataset_name, profile, request, findings, charts, tables, plan, trace, provider, limitations, generated)
    (out_dir / "report.html").write_text(html_doc, encoding="utf-8")

    csv_path = out_dir / "findings.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["type", "title", "detail", "evidence"])
        for f in findings:
            writer.writerow([f.get("kind", "finding"), f.get("title", ""), f.get("detail", ""), json.dumps(f.get("evidence", {}), default=str)[:800]])

    pdf_path = out_dir / "report.pdf"
    try:
        _pdf(str(pdf_path), title, dataset_name, profile, request, findings, charts, plan, provider, limitations, generated)
    except Exception:  # noqa: BLE001 - PDF is optional, the report still exists
        pdf_path = None  # type: ignore[assignment]

    return {
        "markdown": str(out_dir / "report.md"),
        "html": str(out_dir / "report.html"),
        "pdf": str(pdf_path) if pdf_path else "",
        "csv": str(csv_path),
    }


def _markdown(title, dataset_name, profile, request, findings, charts, plan, provider, limitations, generated) -> str:
    lines = [f"# {title}", "", f"**Dataset:** {dataset_name}  ", f"**Generated:** {generated}  ", f"**Analysis engine:** {provider}", "", "## Executive summary", ""]
    summary = [f for f in findings if f.get("kind") == "summary"]
    if summary:
        lines.append(summary[0]["detail"])
    else:
        lines.append(f"Analysis of `{dataset_name}` ({profile.get('rows', 0):,} rows x {profile.get('columns', 0)} columns) for the request: _{request}_.")
    lines += ["", "## Dataset overview", "", f"- Rows: {profile.get('rows', 0):,}", f"- Columns: {profile.get('columns', 0)}", f"- Duplicate rows: {profile.get('duplicate_rows', 0):,}", f"- Missing cells: {profile.get('missing_pct', 0)}%", f"- Data quality score: {profile.get('quality', {}).get('score', 'n/a')}/100", ""]
    lines += ["## Analysis methodology", ""]
    for step in plan:
        lines.append(f"1. **{step.get('agent', 'agent')}** -> `{step.get('tool')}` - {step.get('reason', '')}")
    lines += ["", "## Key findings", ""]
    for f in findings:
        if f.get("kind") in ("finding", "insight"):
            lines.append(f"### {f.get('title', 'Finding')}")
            lines.append(f.get("detail", ""))
            if f.get("evidence"):
                lines.append(f"\n_Evidence:_ `{json.dumps(f['evidence'], default=str)[:400]}`")
            lines.append("")
    if charts:
        lines += ["## Visualizations", ""]
        for c in charts:
            lines.append(f"- **{c.get('title')}** ({c.get('chart_type')}) - {c.get('explanation', '')}")
        lines.append("")
    recs = [f for f in findings if f.get("kind") == "recommendation"]
    if recs:
        lines += ["## Recommendations", ""]
        for r in recs:
            lines.append(f"- **{r.get('title')}**: {r.get('detail')}")
        lines.append("")
    lines += ["## Limitations", ""]
    for lim in limitations:
        lines.append(f"- {lim}")
    lines.append("")
    return "\n".join(lines)


def _html(title, dataset_name, profile, request, findings, charts, tables, plan, trace, provider, limitations, generated) -> str:
    def esc(v: Any) -> str:
        return html.escape(str(v))

    cards = []
    for label, value in (
        ("Rows", f"{profile.get('rows', 0):,}"),
        ("Columns", f"{profile.get('columns', 0)}"),
        ("Missing", f"{profile.get('missing_pct', 0)}%"),
        ("Quality", f"{profile.get('quality', {}).get('score', 'n/a')}/100"),
    ):
        cards.append(f'<div class="kpi"><span>{esc(label)}</span><strong>{esc(value)}</strong></div>')

    finding_html = []
    for f in findings:
        if f.get("kind") in ("finding", "insight", "summary"):
            evidence = f'<pre>{esc(json.dumps(f.get("evidence", {}), default=str)[:600])}</pre>' if f.get("evidence") else ""
            finding_html.append(f'<article class="finding"><h3>{esc(f.get("title", "Finding"))}</h3><p>{esc(f.get("detail", ""))}</p>{evidence}</article>')

    chart_html = [f'<li><strong>{esc(c.get("title"))}</strong> <em>({esc(c.get("chart_type"))})</em><br/>{esc(c.get("explanation", ""))}</li>' for c in charts]
    plan_html = [f'<li><code>{esc(s.get("tool"))}</code> <span>{esc(s.get("reason", ""))}</span></li>' for s in plan]
    rec_html = [f'<li><strong>{esc(r.get("title"))}</strong>: {esc(r.get("detail"))}</li>' for r in findings if r.get("kind") == "recommendation"]
    lim_html = "".join(f"<li>{esc(x)}</li>" for x in limitations)

    table_html = ""
    for t in tables[:3]:
        head = "".join(f"<th>{esc(c)}</th>" for c in t.get("columns", []))
        body = "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in row.values()) + "</tr>" for row in t.get("rows", [])[:12])
        table_html += f'<h3>{esc(t.get("title", "Result"))}</h3><div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{esc(title)}</title>
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:#070B1A; color:#E2E8F0; font-family:Inter, system-ui, -apple-system, "Segoe UI", sans-serif; line-height:1.65; }}
.wrap {{ max-width: 900px; margin: 0 auto; padding: 56px 28px 80px; }}
header.hero {{ background: linear-gradient(135deg, rgba(99,102,241,.25), rgba(139,92,246,.18) 45%, rgba(45,212,191,.16)); border:1px solid rgba(148,163,184,.18); border-radius:22px; padding:34px; }}
h1 {{ font-size: 34px; margin:0 0 8px; letter-spacing:-.02em; }}
h2 {{ font-size: 20px; margin: 40px 0 14px; letter-spacing:-.01em; }}
h3 {{ font-size: 16px; margin: 18px 0 6px; color:#C7D2FE; }}
.meta {{ color:#94A3B8; font-size: 13px; }}
.kpis {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap:12px; margin-top:22px; }}
.kpi {{ background: rgba(15,23,42,.7); border:1px solid rgba(148,163,184,.16); border-radius:14px; padding:14px 16px; display:flex; flex-direction:column; gap:4px; }}
.kpi span {{ color:#94A3B8; font-size:12px; text-transform:uppercase; letter-spacing:.08em; }}
.kpi strong {{ font-size: 20px; }}
.finding {{ background: rgba(15,23,42,.55); border:1px solid rgba(148,163,184,.14); border-left:3px solid #6366F1; border-radius:12px; padding:16px 18px; margin:12px 0; }}
pre {{ background:#020617; border:1px solid rgba(148,163,184,.14); border-radius:10px; padding:10px; overflow:auto; font-size:12px; color:#93C5FD; }}
table {{ width:100%; border-collapse: collapse; font-size: 13px; }}
th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid rgba(148,163,184,.14); }}
.table-wrap {{ overflow:auto; border:1px solid rgba(148,163,184,.14); border-radius:12px; }}
li {{ margin: 6px 0; }}
code {{ background: rgba(99,102,241,.16); color:#C7D2FE; padding:2px 6px; border-radius:6px; font-size:12px; }}
footer {{ margin-top:48px; color:#64748B; font-size:12px; }}
</style></head><body><div class="wrap">
<header class="hero">
<p class="meta">DataMind AI · Autonomous analysis report</p>
<h1>{esc(title)}</h1>
<p class="meta">Dataset: <strong>{esc(dataset_name)}</strong> · Generated {esc(generated)} · Engine: {esc(provider)}</p>
<div class="kpis">{''.join(cards)}</div>
</header>
<h2>Executive summary</h2>
<p>{esc(request)}</p>
<h2>Analysis methodology</h2><ol>{''.join(plan_html)}</ol>
<h2>Key findings</h2>
{''.join(finding_html) or '<p>No findings recorded.</p>'}
<h2>Visualizations</h2><ul>{''.join(chart_html) or '<li>No charts generated.</li>'}</ul>
{table_html}
<h2>Recommendations</h2><ul>{''.join(rec_html) or '<li>No recommendations recorded.</li>'}</ul>
<h2>Limitations</h2><ul>{lim_html}</ul>
<footer>Generated by DataMind AI. Charts and numbers come from the uploaded dataset through executed tool calls; documentation passages are cited separately from dataset results.</footer>
</div></body></html>"""


def _pdf(path, title, dataset_name, profile, request, findings, charts, plan, provider, limitations, generated) -> None:
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontSize=20, leading=24, textColor=colors.HexColor("#1E1B4B"))
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13, leading=17, textColor=colors.HexColor("#4338CA"), spaceBefore=14, spaceAfter=6)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1F2937"))
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.HexColor("#6B7280"))
    story = [
        Paragraph(html.escape(title), h1),
        Paragraph(f"DataMind AI · Dataset: {html.escape(dataset_name)} · {html.escape(generated)} · Engine: {html.escape(provider)}", small),
        Spacer(1, 8),
    ]
    kpi_rows = [["Rows", "Columns", "Missing", "Quality"], [f"{profile.get('rows', 0):,}", str(profile.get("columns", 0)), f"{profile.get('missing_pct', 0)}%", f"{profile.get('quality', {}).get('score', 'n/a')}/100"]]
    table = Table(kpi_rows, colWidths=[40 * mm] * 4)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FF")), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C7D2FE")), ("FONTSIZE", (0, 0), (-1, -1), 9), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story += [table, Paragraph("Executive summary", h2), Paragraph(html.escape(request), body)]
    story += [Paragraph("Analysis methodology", h2)]
    story.append(ListFlowable([ListItem(Paragraph(f"<b>{html.escape(str(s.get('agent')))}</b> -> <code>{html.escape(str(s.get('tool')))}</code>: {html.escape(str(s.get('reason', '')))}", body)) for s in plan], bulletType="1"))
    story += [Paragraph("Key findings", h2)]
    for f in findings:
        if f.get("kind") in ("finding", "insight", "summary"):
            story.append(Paragraph(f"<b>{html.escape(str(f.get('title')))}</b>", body))
            story.append(Paragraph(html.escape(str(f.get("detail", ""))), body))
            story.append(Spacer(1, 4))
    if charts:
        story += [Paragraph("Visualizations", h2)]
        story.append(ListFlowable([ListItem(Paragraph(f"<b>{html.escape(str(c.get('title')))}</b> ({html.escape(str(c.get('chart_type')))}): {html.escape(str(c.get('explanation', '')))}", body)) for c in charts], bulletType="bullet"))
    recs = [f for f in findings if f.get("kind") == "recommendation"]
    if recs:
        story += [Paragraph("Recommendations", h2)]
        story.append(ListFlowable([ListItem(Paragraph(f"<b>{html.escape(str(r.get('title')))}</b>: {html.escape(str(r.get('detail')))}", body)) for r in recs], bulletType="bullet"))
    story += [Paragraph("Limitations", h2)]
    story.append(ListFlowable([ListItem(Paragraph(html.escape(x), body)) for x in limitations], bulletType="bullet"))
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title=title)
    doc.build(story)
