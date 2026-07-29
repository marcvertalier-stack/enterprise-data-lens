"""Human-readable summary derived from the structured report."""

from __future__ import annotations

from enterprise_data_lens.models import InspectionReport


def render_summary(report: InspectionReport) -> str:
    lines: list[str] = []
    lines.append(f"File: {report.file.path}")
    lines.append(f"Format: {report.file.format}")
    lines.append(f"Tables: {report.summary.table_count}")
    lines.append(f"Issues: {report.summary.issue_count}")
    if report.summary.issue_counts_by_severity:
        severity_parts = [
            f"{severity}={count}"
            for severity, count in sorted(report.summary.issue_counts_by_severity.items())
        ]
        lines.append("Severity: " + ", ".join(severity_parts))
    if report.summary.highlights:
        lines.append("Highlights:")
        for highlight in report.summary.highlights:
            lines.append(f"- {highlight}")
    else:
        lines.append("Highlights: none")
    lines.append("")
    for table in report.tables:
        location = table.location
        where = location.sheet or "csv"
        lines.append(
            f"Table {table.table_id} ({where} {location.range or ''}): "
            f"{location.row_count} rows x {location.column_count} cols "
            f"(confidence={location.confidence})"
        )
    return "\n".join(lines).rstrip() + "\n"
