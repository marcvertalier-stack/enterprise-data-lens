"""Serialize inspection reports to stable JSON-ready dictionaries."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from enterprise_data_lens.models import InspectionReport


def report_to_dict(report: InspectionReport) -> dict[str, Any]:
    return report.to_dict()


def write_json_report(report: InspectionReport, path: str | Path) -> None:
    output_path = Path(path)
    payload = report_to_dict(report)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=False)
        handle.write("\n")
