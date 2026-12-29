"""Report generation tool."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..db import SessionLocal
from ..models import Dataset, Report
from ..services.report_service import render_report
from .registry import ToolContext, register


class ReportArgs(BaseModel):
    title: str = Field(default="Analysis report", description="Report title.")
    include_charts: bool = Field(default=True)


@register(
    "generate_report",
    "Compile the analysis performed so far into a downloadable report (Markdown, HTML, PDF and a findings CSV).",
    ReportArgs,
    category="report",
)
def generate_report(ctx: ToolContext, args: ReportArgs) -> dict[str, Any]:
    import uuid

    findings = ctx.artifacts.get("findings", [])
    charts = ctx.artifacts.get("charts", []) if args.include_charts else []
    tables = ctx.artifacts.get("tables", [])
    plan = ctx.artifacts.get("plan", [])
    trace = ctx.artifacts.get("trace", [])
    request = ctx.artifacts.get("request", "")
    provider = ctx.artifacts.get("provider", "local")
    limitations = ctx.artifacts.get("limitations", [])

    dataset_name = "Dataset"
    profile: dict[str, Any] = {}
    if ctx.dataset_id:
        with SessionLocal() as db:
            ds = db.get(Dataset, ctx.dataset_id)
            if ds is not None:
                dataset_name = ds.name
                profile = ds.profile_json or {}

    report_id = uuid.uuid4().hex[:24]
    paths = render_report(
        report_id=report_id,
        title=args.title,
        dataset_name=dataset_name,
        profile=profile,
        request=request,
        findings=findings,
        charts=charts,
        tables=tables,
        plan=plan,
        trace=trace,
        provider=provider,
        limitations=limitations,
    )
    with SessionLocal() as db:
        db.add(
            Report(
                id=report_id,
                session_id=ctx.session_id,
                conversation_id=ctx.conversation_id,
                dataset_id=ctx.dataset_id,
                title=args.title,
                markdown_path=paths["markdown"],
                html_path=paths["html"],
                pdf_path=paths["pdf"] or None,
                csv_path=paths["csv"],
                summary=next((f.get("detail", "") for f in findings if f.get("kind") == "summary"), ""),
            )
        )
        db.commit()
    return {
        "report_id": report_id,
        "files": paths,
        "download_urls": {
            "html": f"/api/reports/{report_id}/download?format=html",
            "pdf": f"/api/reports/{report_id}/download?format=pdf",
            "markdown": f"/api/reports/{report_id}/download?format=md",
            "csv": f"/api/reports/{report_id}/download?format=csv",
        },
        "summary": f"Report '{args.title}' generated with {len(findings)} findings and {len(charts)} charts.",
    }
