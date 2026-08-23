"""Load the dedicated columns-scope configuration from YAML."""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class SheetColumns:
    pattern: str
    columns: list[str]


@dataclass
class ColumnsConfig:
    sheets: list[SheetColumns] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> ColumnsConfig:
        if not data:
            raise ValueError("Columns config must declare a 'sheets' mapping.")
        raw_sheets = data.get("sheets")
        if not isinstance(raw_sheets, dict) or not raw_sheets:
            raise ValueError(
                "Columns config must declare a non-empty 'sheets' mapping."
            )
        sheets = [
            _sheet_columns_from_mapping(str(pattern), raw_sheet)
            for pattern, raw_sheet in raw_sheets.items()
        ]
        return cls(sheets=sheets)


def columns_for_sheet(
    config: ColumnsConfig, sheet_name: str | None
) -> list[str] | None:
    """Return declared columns when the sheet matches, else None (out of scope)."""
    name = "csv" if sheet_name is None else sheet_name
    for spec in config.sheets:
        if fnmatch.fnmatch(name, spec.pattern):
            return spec.columns
    return None


def restrict_table_columns(
    *,
    column_names: list[str],
    data_rows: list[list[Any]],
    declared_columns: list[str],
) -> tuple[list[str], list[list[Any]], list[str]]:
    """Keep declared columns only, in config order. Extra source columns are dropped."""
    index_by_name = {name: index for index, name in enumerate(column_names)}
    kept_names: list[str] = []
    kept_indexes: list[int] = []
    missing: list[str] = []
    for declared in declared_columns:
        index = index_by_name.get(declared)
        if index is None:
            missing.append(declared)
            continue
        kept_names.append(declared)
        kept_indexes.append(index)
    kept_rows = [
        [row[index] if index < len(row) else None for index in kept_indexes]
        for row in data_rows
    ]
    return kept_names, kept_rows, missing


def _sheet_columns_from_mapping(pattern: str, raw_sheet: Any) -> SheetColumns:
    if not isinstance(raw_sheet, dict):
        raise TypeError(f"Sheet '{pattern}' must be a mapping with a 'columns' list.")
    columns = list(raw_sheet.get("columns") or [])
    if not columns:
        raise ValueError(f"Sheet '{pattern}' must declare at least one column.")
    if not all(isinstance(column, str) and column for column in columns):
        raise TypeError(f"Sheet '{pattern}' columns must be non-empty strings.")
    return SheetColumns(pattern=pattern, columns=columns)


def load_columns_config(path: str | Path | None) -> ColumnsConfig | None:
    if path is None:
        return None
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"Columns config not found: {config_path}")
    with config_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}
    if not isinstance(raw, dict):
        raise TypeError(f"Columns config must be a mapping: {config_path}")
    return ColumnsConfig.from_dict(raw)
