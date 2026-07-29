"""Load inspector configuration from YAML."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class PrimaryKeyConfig:
    columns: list[str] = field(default_factory=list)


@dataclass
class InspectorConfig:
    primary_key: PrimaryKeyConfig = field(default_factory=PrimaryKeyConfig)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> InspectorConfig:
        if not data:
            return cls()
        primary_key_data = data.get("primary_key") or {}
        columns = list(primary_key_data.get("columns") or [])
        return cls(primary_key=PrimaryKeyConfig(columns=columns))


def load_config(path: str | Path | None) -> InspectorConfig:
    if path is None:
        return InspectorConfig()
    config_path = Path(path)
    with config_path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}
    if not isinstance(raw, dict):
        raise TypeError(f"Inspector config must be a mapping: {config_path}")
    return InspectorConfig.from_dict(raw)
