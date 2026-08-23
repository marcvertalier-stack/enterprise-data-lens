"""Deterministic inspection pipeline."""

from __future__ import annotations

from pathlib import Path

from enterprise_data_lens.columns_config import (
    ColumnsConfig,
    columns_for_sheet,
    load_columns_config,
    restrict_table_columns,
)
from enterprise_data_lens.config import InspectorConfig, load_config
from enterprise_data_lens.detection.tables import (
    detect_header_row,
    detect_tables_in_grid,
    extract_table_frame,
    range_address,
    table_from_header_row,
)
from enterprise_data_lens.io.csv_reader import read_csv_grid
from enterprise_data_lens.io.xlsx_reader import read_xlsx_sheets
from enterprise_data_lens.models import (
    ColumnProfile,
    FileInfo,
    InspectionReport,
    Issue,
    SheetInfo,
    Summary,
    TableLocation,
    TableReport,
)
from enterprise_data_lens.profiling.completeness import analyze_completeness
from enterprise_data_lens.profiling.duplicates import analyze_duplicates
from enterprise_data_lens.profiling.keys import analyze_primary_key
from enterprise_data_lens.profiling.statistics import analyze_statistics
from enterprise_data_lens.profiling.structure import analyze_structure
from enterprise_data_lens.profiling.suspicious_rows import analyze_suspicious_rows
from enterprise_data_lens.profiling.types import analyze_types
from enterprise_data_lens.reporting.json_report import report_to_dict


def _build_summary(tables: list[TableReport], issues: list[Issue]) -> Summary:
    by_severity: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for issue in issues:
        by_severity[issue.severity] = by_severity.get(issue.severity, 0) + 1
        by_type[issue.type] = by_type.get(issue.type, 0) + 1
    highlights: list[str] = []
    for issue in issues:
        if issue.severity in {"error", "warning"}:
            highlights.append(issue.description)
        if len(highlights) >= 10:
            break
    if not highlights:
        for issue in issues[:5]:
            highlights.append(issue.description)
    return Summary(
        table_count=len(tables),
        issue_count=len(issues),
        issue_counts_by_severity=dict(sorted(by_severity.items())),
        issue_counts_by_type=dict(sorted(by_type.items())),
        highlights=highlights,
    )


def _profile_table(
    *,
    table_id: str,
    sheet_name: str | None,
    detected,
    column_names: list[str],
    data_rows: list,
    row_numbers: list[int],
    config: InspectorConfig,
    merged_ranges: list[str] | None = None,
) -> tuple[TableReport, list[Issue]]:
    issues: list[Issue] = []
    structure, structure_issues = analyze_structure(
        table_id=table_id,
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
    )
    issues.extend(structure_issues)

    completeness, incomplete_rows, completeness_issues = analyze_completeness(
        table_id=table_id,
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
    )
    issues.extend(completeness_issues)

    type_profiles, type_issues = analyze_types(
        table_id=table_id,
        column_names=column_names,
        data_rows=data_rows,
    )
    issues.extend(type_issues)

    stats_profiles, stats_issues = analyze_statistics(
        table_id=table_id,
        column_names=column_names,
        data_rows=data_rows,
        type_profiles=type_profiles,
        completeness=completeness,
    )
    issues.extend(stats_issues)

    primary_key, candidate_keys, key_issues = analyze_primary_key(
        table_id=table_id,
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
        declared_columns=config.primary_key.columns,
    )
    issues.extend(key_issues)

    duplicate_rows, duplicate_issues = analyze_duplicates(
        table_id=table_id,
        data_rows=data_rows,
        row_numbers=row_numbers,
    )
    issues.extend(duplicate_issues)

    suspicious_rows, suspicious_issues = analyze_suspicious_rows(
        table_id=table_id,
        column_names=column_names,
        data_rows=data_rows,
        row_numbers=row_numbers,
        structure=structure,
    )
    issues.extend(suspicious_issues)

    if merged_ranges:
        structure = {**structure, "merged_ranges": merged_ranges}
        issues.append(
            Issue(
                type="merged_cells",
                severity="info",
                table_id=table_id,
                observed={"merged_ranges": merged_ranges},
                description=(
                    f"Sheet contains {len(merged_ranges)} merged cell range(s)."
                ),
            )
        )

    completeness_by_name = {item["name"]: item for item in completeness}
    type_by_name = {item["name"]: item for item in type_profiles}
    stats_by_name = {item["name"]: item for item in stats_profiles}
    columns: list[ColumnProfile] = []
    for name in column_names:
        completeness_item = completeness_by_name[name]
        type_item = type_by_name[name]
        stats_item = stats_by_name[name]
        columns.append(
            ColumnProfile(
                name=name,
                detected_type=type_item["detected_type"],
                empty_count=completeness_item["empty_count"],
                empty_ratio=completeness_item["empty_ratio"],
                filled_count=completeness_item["filled_count"],
                type_consistency_ratio=type_item["type_consistency_ratio"],
                incompatible_values=type_item["incompatible_values"],
                numbers_as_text_count=type_item["numbers_as_text_count"],
                dates_as_text_count=type_item["dates_as_text_count"],
                statistics=stats_item["statistics"],
                is_constant=stats_item["is_constant"],
                is_nearly_empty=stats_item["is_nearly_empty"],
            )
        )

    location = TableLocation(
        sheet=sheet_name,
        range=range_address(
            detected.min_row,
            detected.max_row,
            detected.min_col,
            detected.max_col,
        ),
        header_row=detected.header_row,
        data_range=range_address(
            detected.data_min_row,
            detected.data_max_row,
            detected.min_col,
            detected.max_col,
        ),
        row_count=len(data_rows),
        column_count=len(column_names),
        confidence=detected.confidence,
    )
    table = TableReport(
        table_id=table_id,
        location=location,
        column_names=column_names,
        structure=structure,
        columns=columns,
        primary_key=primary_key,
        candidate_keys=candidate_keys,
        duplicate_rows=duplicate_rows,
        suspicious_rows=suspicious_rows,
        incomplete_rows=incomplete_rows,
    )
    return table, issues


def _resolve_columns_config(
    columns_config: ColumnsConfig | str | Path | None,
) -> ColumnsConfig | None:
    if isinstance(columns_config, ColumnsConfig):
        return columns_config
    return load_columns_config(columns_config)


def _detect_tables_for_sheet(
    grid,
    *,
    sheet_name: str | None,
    origin_row: int = 1,
    origin_col: int = 1,
    excel_tables: list | None = None,
    declared_columns: list[str] | None = None,
):
    if declared_columns:
        header_index = detect_header_row(grid, declared_columns)
        if header_index is not None:
            return [
                table_from_header_row(
                    grid,
                    header_index,
                    sheet_name=sheet_name,
                    origin_row=origin_row,
                    origin_col=origin_col,
                )
            ]
    return detect_tables_in_grid(
        grid,
        sheet_name=sheet_name,
        origin_row=origin_row,
        origin_col=origin_col,
        excel_tables=excel_tables,
    )


def _restrict_detected_table(
    *,
    table_id: str,
    sheet_name: str | None,
    column_names: list[str],
    data_rows: list,
    columns_config: ColumnsConfig | None,
) -> tuple[list[str], list, list[Issue]] | None:
    """Return restricted columns/rows, or None when the sheet is out of scope."""
    if columns_config is None:
        return column_names, data_rows, []
    declared_columns = columns_for_sheet(columns_config, sheet_name)
    if declared_columns is None:
        return None
    kept_names, kept_rows, missing = restrict_table_columns(
        column_names=column_names,
        data_rows=data_rows,
        declared_columns=declared_columns,
    )
    missing_issues = [
        Issue(
            type="declared_column_missing",
            severity="error",
            table_id=table_id,
            column=column,
            description=(
                f'Declared column "{column}" is missing from sheet '
                f'"{sheet_name or "csv"}".'
            ),
        )
        for column in missing
    ]
    return kept_names, kept_rows, missing_issues


def inspect_file(
    path: str | Path,
    config: InspectorConfig | str | Path | None = None,
    columns_config: ColumnsConfig | str | Path | None = None,
) -> InspectionReport:
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if isinstance(config, InspectorConfig):
        inspector_config = config
    else:
        inspector_config = load_config(config)
    columns_scope = _resolve_columns_config(columns_config)

    suffix = file_path.suffix.lower()
    file_info = FileInfo(
        path=str(file_path),
        format=suffix.lstrip(".") or "unknown",
        size_bytes=file_path.stat().st_size,
    )

    tables: list[TableReport] = []
    sheets: list[SheetInfo] = []
    issues: list[Issue] = []
    table_index = 0

    if suffix == ".csv":
        grid = read_csv_grid(file_path)
        declared_columns = (
            columns_for_sheet(columns_scope, None) if columns_scope else None
        )
        detected_tables = _detect_tables_for_sheet(
            grid,
            sheet_name=None,
            declared_columns=declared_columns,
        )
        scoped_tables = 0
        for detected in detected_tables:
            column_names, data_rows, row_numbers = extract_table_frame(grid, detected)
            table_index += 1
            table_id = f"table_{table_index}"
            restricted = _restrict_detected_table(
                table_id=table_id,
                sheet_name=None,
                column_names=column_names,
                data_rows=data_rows,
                columns_config=columns_scope,
            )
            if restricted is None:
                continue
            column_names, data_rows, scope_issues = restricted
            table, table_issues = _profile_table(
                table_id=table_id,
                sheet_name=None,
                detected=detected,
                column_names=column_names,
                data_rows=data_rows,
                row_numbers=row_numbers,
                config=inspector_config,
            )
            tables.append(table)
            issues.extend(scope_issues)
            issues.extend(table_issues)
            scoped_tables += 1
        if columns_scope is None or scoped_tables:
            sheets.append(
                SheetInfo(name="csv", used_range=None, table_count=scoped_tables)
            )
    elif suffix in {".xlsx", ".xlsm"}:
        excel_sheets = read_xlsx_sheets(file_path)
        for sheet in excel_sheets:
            origin_row = 1
            origin_col = 1
            if sheet.used_range:
                from openpyxl.utils.cell import range_boundaries

                min_col, min_row, _, _ = range_boundaries(sheet.used_range)
                origin_row = min_row
                origin_col = min_col
            declared_columns = (
                columns_for_sheet(columns_scope, sheet.name) if columns_scope else None
            )
            if columns_scope is not None and declared_columns is None:
                continue
            detected_tables = _detect_tables_for_sheet(
                sheet.grid,
                sheet_name=sheet.name,
                origin_row=origin_row,
                origin_col=origin_col,
                excel_tables=sheet.excel_tables,
                declared_columns=declared_columns,
            )
            scoped_tables = 0
            for detected in detected_tables:
                column_names, data_rows, row_numbers = extract_table_frame(
                    sheet.grid,
                    detected,
                    origin_row=origin_row,
                    origin_col=origin_col,
                )
                table_index += 1
                table_id = f"table_{table_index}"
                restricted = _restrict_detected_table(
                    table_id=table_id,
                    sheet_name=sheet.name,
                    column_names=column_names,
                    data_rows=data_rows,
                    columns_config=columns_scope,
                )
                if restricted is None:
                    continue
                column_names, data_rows, scope_issues = restricted
                table, table_issues = _profile_table(
                    table_id=table_id,
                    sheet_name=sheet.name,
                    detected=detected,
                    column_names=column_names,
                    data_rows=data_rows,
                    row_numbers=row_numbers,
                    config=inspector_config,
                    merged_ranges=sheet.merged_ranges or None,
                )
                tables.append(table)
                issues.extend(scope_issues)
                issues.extend(table_issues)
                scoped_tables += 1
            sheets.append(
                SheetInfo(
                    name=sheet.name,
                    used_range=sheet.used_range,
                    table_count=scoped_tables,
                )
            )
    else:
        raise ValueError(
            f"Unsupported format '{suffix}'. Supported formats: .csv, .xlsx"
        )

    issues.sort(
        key=lambda issue: (
            issue.table_id or "",
            issue.type,
            issue.column or "",
            issue.row if issue.row is not None else -1,
        )
    )
    summary = _build_summary(tables, issues)
    return InspectionReport(
        file=file_info,
        sheets=sheets,
        tables=tables,
        issues=issues,
        summary=summary,
    )


def inspect_file_as_dict(
    path: str | Path,
    config: InspectorConfig | str | Path | None = None,
    columns_config: ColumnsConfig | str | Path | None = None,
) -> dict:
    """Library helper returning the stable JSON-ready report dictionary.

    Future LLM interpretation layers can consume this payload without
    re-reading or transforming the source file.
    """
    return report_to_dict(
        inspect_file(path, config=config, columns_config=columns_config)
    )
