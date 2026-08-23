"""Deterministic detection of tabular ranges in a grid."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from openpyxl.utils import get_column_letter

from enterprise_data_lens.values import cell_text, is_empty

# First 20 rows only; exact subset match of declared names (Flash Magasin).
HEADER_SCAN_MAX_ROWS = 20


@dataclass
class DetectedTable:
    sheet: str | None
    min_row: int
    max_row: int
    min_col: int
    max_col: int
    header_row: int
    data_min_row: int
    data_max_row: int
    confidence: float
    source: str


def _range_address(min_row: int, max_row: int, min_col: int, max_col: int) -> str:
    return (
        f"{get_column_letter(min_col)}{min_row}:{get_column_letter(max_col)}{max_row}"
    )


def range_address(min_row: int, max_row: int, min_col: int, max_col: int) -> str:
    return _range_address(min_row, max_row, min_col, max_col)


def _row_non_empty_mask(grid: list[list[Any]]) -> list[bool]:
    return [any(not is_empty(value) for value in row) for row in grid]


def _col_non_empty_mask(grid: list[list[Any]]) -> list[bool]:
    if not grid:
        return []
    column_count = max(len(row) for row in grid)
    mask: list[bool] = []
    for col_index in range(column_count):
        filled = False
        for row in grid:
            if col_index < len(row) and not is_empty(row[col_index]):
                filled = True
                break
        mask.append(filled)
    return mask


def _contiguous_segments(mask: list[bool]) -> list[tuple[int, int]]:
    segments: list[tuple[int, int]] = []
    start: int | None = None
    for index, active in enumerate(mask):
        if active and start is None:
            start = index
        elif not active and start is not None:
            segments.append((start, index - 1))
            start = None
    if start is not None:
        segments.append((start, len(mask) - 1))
    return segments


def _subgrid(
    grid: list[list[Any]],
    row_start: int,
    row_end: int,
    col_start: int,
    col_end: int,
) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for row in grid[row_start : row_end + 1]:
        padded = list(row) + [None] * max(0, col_end + 1 - len(row))
        rows.append(padded[col_start : col_end + 1])
    return rows


def _filled_ratio(grid: list[list[Any]]) -> float:
    if not grid or not grid[0]:
        return 0.0
    total = len(grid) * len(grid[0])
    filled = sum(1 for row in grid for value in row if not is_empty(value))
    return filled / total if total else 0.0


def _row_widths(grid: list[list[Any]]) -> list[int]:
    widths: list[int] = []
    for row in grid:
        last = -1
        for index, value in enumerate(row):
            if not is_empty(value):
                last = index
        widths.append(last + 1)
    return [width for width in widths if width > 0]


def _width_consistency(grid: list[list[Any]]) -> float:
    widths = _row_widths(grid)
    if not widths:
        return 0.0
    mode = max(set(widths), key=widths.count)
    return widths.count(mode) / len(widths)


def _looks_like_header(row: list[Any]) -> bool:
    non_empty = [value for value in row if not is_empty(value)]
    if not non_empty:
        return False
    text_like = 0
    for value in non_empty:
        text = cell_text(value)
        if text == "":
            continue
        if isinstance(value, str):
            text_like += 1
            continue
        # Numbers/dates as headers are less likely.
    return text_like / len(non_empty) >= 0.6


def _header_uniqueness(row: list[Any]) -> float:
    labels = [cell_text(value).lower() for value in row if not is_empty(value)]
    if not labels:
        return 0.0
    return len(set(labels)) / len(labels)


def _score_candidate(grid: list[list[Any]], header_index: int) -> float:
    if not grid:
        return 0.0
    density = _filled_ratio(grid)
    consistency = _width_consistency(grid)
    header_score = 0.0
    if 0 <= header_index < len(grid):
        header_row = grid[header_index]
        header_score = 0.5 * float(_looks_like_header(header_row))
        header_score += 0.5 * _header_uniqueness(header_row)
    data_rows = len(grid) - 1 if len(grid) > 1 else 0
    size_score = min(1.0, data_rows / 5.0) if data_rows else 0.0
    return round(
        0.35 * density + 0.25 * consistency + 0.25 * header_score + 0.15 * size_score,
        4,
    )


def detect_header_row(
    grid: list[list[Any]],
    columns: list[str] | set[str],
    *,
    max_rows: int = HEADER_SCAN_MAX_ROWS,
) -> int | None:
    """0-based index of the first header row, or None.

    A row matches if, after strip, it contains every name in `columns`
    (extra cells ignored). First match wins. No fuzzy matching or scoring.
    """
    expected = {str(column).strip() for column in columns}
    if not expected:
        return None
    for index, row in enumerate(grid[:max_rows]):
        values = {cell_text(value) for value in row if not is_empty(value)}
        if expected.issubset(values):
            return index
    return None


def table_from_header_row(
    grid: list[list[Any]],
    header_index: int,
    *,
    sheet_name: str | None = None,
    origin_row: int = 1,
    origin_col: int = 1,
) -> DetectedTable:
    """Build a table that starts at a header row found by declared names."""
    header = grid[header_index] if 0 <= header_index < len(grid) else []
    filled = [index for index, value in enumerate(header) if not is_empty(value)]
    local_min = filled[0] if filled else 0
    local_max = filled[-1] if filled else max(len(header) - 1, 0)
    header_row = origin_row + header_index
    max_row = origin_row + len(grid) - 1
    return DetectedTable(
        sheet=sheet_name,
        min_row=header_row,
        max_row=max_row,
        min_col=origin_col + local_min,
        max_col=origin_col + local_max,
        header_row=header_row,
        data_min_row=header_row + 1 if max_row > header_row else header_row,
        data_max_row=max_row,
        confidence=0.98,
        source="declared_columns",
    )


def _choose_header_row(block: list[list[Any]]) -> int:
    if not block:
        return 0
    best_index = 0
    best_score = -1.0
    max_probe = min(3, len(block))
    for index in range(max_probe):
        score = 0.0
        if _looks_like_header(block[index]):
            score += 1.0
        score += _header_uniqueness(block[index])
        # Prefer a header followed by at least one denser data-like row.
        if index + 1 < len(block):
            next_density = _filled_ratio([block[index + 1]])
            header_density = _filled_ratio([block[index]])
            if next_density >= header_density * 0.5:
                score += 0.3
        if score > best_score:
            best_score = score
            best_index = index
    return best_index


def _parse_excel_ref(ref: str) -> tuple[int, int, int, int]:
    from openpyxl.utils.cell import range_boundaries

    min_col, min_row, max_col, max_row = range_boundaries(ref)
    return min_row, max_row, min_col, max_col


def detect_tables_in_grid(
    grid: list[list[Any]],
    *,
    sheet_name: str | None = None,
    origin_row: int = 1,
    origin_col: int = 1,
    excel_tables: list[dict[str, str]] | None = None,
) -> list[DetectedTable]:
    """Detect one or more tabular regions in a dense grid.

    Coordinates are 1-based spreadsheet coordinates using the provided origin.
    """
    if not grid:
        return []

    detected: list[DetectedTable] = []
    used_cells: set[tuple[int, int]] = set()

    for excel_table in excel_tables or []:
        ref = excel_table.get("ref")
        if not ref:
            continue
        min_row, max_row, min_col, max_col = _parse_excel_ref(ref)
        local_row_start = min_row - origin_row
        local_row_end = max_row - origin_row
        local_col_start = min_col - origin_col
        local_col_end = max_col - origin_col
        if local_row_start < 0 or local_col_start < 0:
            continue
        if local_row_end >= len(grid):
            continue
        block = _subgrid(
            grid, local_row_start, local_row_end, local_col_start, local_col_end
        )
        header_offset = 0
        data_min = min_row + 1 if max_row > min_row else min_row
        confidence = 0.98
        detected.append(
            DetectedTable(
                sheet=sheet_name,
                min_row=min_row,
                max_row=max_row,
                min_col=min_col,
                max_col=max_col,
                header_row=min_row + header_offset,
                data_min_row=data_min,
                data_max_row=max_row,
                confidence=confidence,
                source="excel_table",
            )
        )
        for row_index in range(min_row, max_row + 1):
            for col_index in range(min_col, max_col + 1):
                used_cells.add((row_index, col_index))

    row_mask = _row_non_empty_mask(grid)
    row_segments = _contiguous_segments(row_mask)

    for row_start, row_end in row_segments:
        band = grid[row_start : row_end + 1]
        col_mask = _col_non_empty_mask(band)
        col_segments = _contiguous_segments(col_mask)
        for col_start, col_end in col_segments:
            block = _subgrid(grid, row_start, row_end, col_start, col_end)
            if _filled_ratio(block) < 0.15 and len(block) < 2:
                continue
            non_empty_cells = sum(
                1 for row in block for value in row if not is_empty(value)
            )
            # Titles, notes, and isolated labels are not tabular ranges.
            if non_empty_cells <= 1:
                continue
            if len(block) == 1:
                non_empty_in_row = sum(1 for value in block[0] if not is_empty(value))
                if non_empty_in_row < 2:
                    continue

            absolute_min_row = origin_row + row_start
            absolute_max_row = origin_row + row_end
            absolute_min_col = origin_col + col_start
            absolute_max_col = origin_col + col_end

            overlaps_existing = False
            for row_index in range(absolute_min_row, absolute_max_row + 1):
                for col_index in range(absolute_min_col, absolute_max_col + 1):
                    if (row_index, col_index) in used_cells:
                        overlaps_existing = True
                        break
                if overlaps_existing:
                    break
            if overlaps_existing:
                continue

            header_offset = _choose_header_row(block)
            # Drop leading title-only rows that are much narrower than the table.
            while header_offset > 0:
                title_width = len([value for value in block[0] if not is_empty(value)])
                table_width = max(len(_row_widths(block[header_offset:]) or [0]), 1)
                if title_width <= max(1, table_width // 2):
                    # Shrink from the top: treat leading row as title outside table.
                    absolute_min_row += 1
                    block = block[1:]
                    header_offset -= 1
                    row_start += 1
                else:
                    break

            if not block:
                continue
            non_empty_cells = sum(
                1 for row in block for value in row if not is_empty(value)
            )
            if non_empty_cells <= 1:
                continue

            header_offset = _choose_header_row(block)
            absolute_min_row = origin_row + row_start
            absolute_max_row = origin_row + row_start + len(block) - 1
            header_row = absolute_min_row + header_offset
            data_min_row = (
                header_row + 1 if absolute_max_row > header_row else header_row
            )
            confidence = _score_candidate(block, header_offset)
            if confidence < 0.25 and len(block) < 2:
                continue

            detected.append(
                DetectedTable(
                    sheet=sheet_name,
                    min_row=absolute_min_row,
                    max_row=absolute_max_row,
                    min_col=absolute_min_col,
                    max_col=absolute_max_col,
                    header_row=header_row,
                    data_min_row=data_min_row,
                    data_max_row=absolute_max_row,
                    confidence=confidence,
                    source="heuristic",
                )
            )
            for row_index in range(absolute_min_row, absolute_max_row + 1):
                for col_index in range(absolute_min_col, absolute_max_col + 1):
                    used_cells.add((row_index, col_index))

    detected.sort(key=lambda table: (table.sheet or "", table.min_row, table.min_col))
    return detected


def extract_table_frame(
    grid: list[list[Any]],
    detected: DetectedTable,
    *,
    origin_row: int = 1,
    origin_col: int = 1,
) -> tuple[list[str], list[list[Any]], list[int]]:
    """Return column names, data rows, and absolute spreadsheet row numbers."""
    local_header = detected.header_row - origin_row
    local_data_start = detected.data_min_row - origin_row
    local_data_end = detected.data_max_row - origin_row
    local_col_start = detected.min_col - origin_col
    local_col_end = detected.max_col - origin_col

    header_values = _subgrid(
        grid, local_header, local_header, local_col_start, local_col_end
    )[0]
    column_names: list[str] = []
    for index, value in enumerate(header_values):
        text = cell_text(value)
        column_names.append(text if text else f"unnamed_{index + 1}")

    data_rows: list[list[Any]] = []
    row_numbers: list[int] = []
    if local_data_start <= local_data_end and local_data_start >= 0:
        for offset, row in enumerate(
            _subgrid(
                grid, local_data_start, local_data_end, local_col_start, local_col_end
            )
        ):
            data_rows.append(row)
            row_numbers.append(detected.data_min_row + offset)
    return column_names, data_rows, row_numbers
