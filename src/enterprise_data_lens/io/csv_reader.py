"""CSV reading for inspection (read-only)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from enterprise_data_lens.values import is_empty


def read_csv_grid(path: Path) -> list[list[Any]]:
    frame = pd.read_csv(path, header=None, dtype=object, keep_default_na=False)
    grid: list[list[Any]] = []
    for row in frame.itertuples(index=False, name=None):
        grid.append([None if is_empty(value) else value for value in row])
    return grid
