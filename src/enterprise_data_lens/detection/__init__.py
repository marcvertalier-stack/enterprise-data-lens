"""Table detection package."""

from enterprise_data_lens.detection.tables import (
    DetectedTable,
    detect_header_row,
    detect_tables_in_grid,
)

__all__ = ["DetectedTable", "detect_header_row", "detect_tables_in_grid"]
