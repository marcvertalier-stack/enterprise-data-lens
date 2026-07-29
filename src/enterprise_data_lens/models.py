"""Report data model for deterministic inspection results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Issue:
    type: str
    severity: str
    table_id: str | None = None
    column: str | None = None
    row: int | None = None
    observed: Any = None
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ColumnProfile:
    name: str
    detected_type: str
    empty_count: int
    empty_ratio: float
    filled_count: int
    type_consistency_ratio: float
    incompatible_values: list[Any] = field(default_factory=list)
    numbers_as_text_count: int = 0
    dates_as_text_count: int = 0
    statistics: dict[str, Any] = field(default_factory=dict)
    is_constant: bool = False
    is_nearly_empty: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PrimaryKeyResult:
    columns: list[str]
    declared: bool
    null_count: int
    distinct_count: int
    unique: bool
    duplicate_count: int
    duplicate_rows: list[int]
    valid: bool
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CandidateKey:
    columns: list[str]
    distinct_count: int
    description: str = "Suggestion only; not a business assertion."

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DuplicateRowsResult:
    duplicate_count: int
    proportion: float
    rows: list[int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TableLocation:
    sheet: str | None
    range: str | None
    header_row: int | None
    data_range: str | None
    row_count: int
    column_count: int
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TableReport:
    table_id: str
    location: TableLocation
    column_names: list[str]
    structure: dict[str, Any]
    columns: list[ColumnProfile]
    primary_key: PrimaryKeyResult | None
    candidate_keys: list[CandidateKey]
    duplicate_rows: DuplicateRowsResult
    suspicious_rows: list[dict[str, Any]]
    incomplete_rows: list[int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "table_id": self.table_id,
            "location": self.location.to_dict(),
            "column_names": self.column_names,
            "structure": self.structure,
            "columns": [column.to_dict() for column in self.columns],
            "primary_key": (
                self.primary_key.to_dict() if self.primary_key is not None else None
            ),
            "candidate_keys": [key.to_dict() for key in self.candidate_keys],
            "duplicate_rows": self.duplicate_rows.to_dict(),
            "suspicious_rows": self.suspicious_rows,
            "incomplete_rows": self.incomplete_rows,
        }


@dataclass
class SheetInfo:
    name: str
    used_range: str | None
    table_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FileInfo:
    path: str
    format: str
    size_bytes: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Summary:
    table_count: int
    issue_count: int
    issue_counts_by_severity: dict[str, int]
    issue_counts_by_type: dict[str, int]
    highlights: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class InspectionReport:
    file: FileInfo
    sheets: list[SheetInfo]
    tables: list[TableReport]
    issues: list[Issue]
    summary: Summary

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file.to_dict(),
            "sheets": [sheet.to_dict() for sheet in self.sheets],
            "tables": [table.to_dict() for table in self.tables],
            "issues": [issue.to_dict() for issue in self.issues],
            "summary": self.summary.to_dict(),
        }
