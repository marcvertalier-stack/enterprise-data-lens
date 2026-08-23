"""Shared test helpers."""

from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"

# Same defect as vendor TBE files: openpyxl rejects duplicate gradient stops.
_DUPLICATE_GRADIENT_FILL = (
    '<fill><gradientFill type="linear">'
    '<stop position="0"><color rgb="FFFFFFFF"/></stop>'
    '<stop position="0"><color rgb="FF000000"/></stop>'
    "</gradientFill></fill>"
)


def fixture_path(*parts: str) -> Path:
    return FIXTURES_DIR.joinpath(*parts)


def copy_xlsx_with_invalid_stylesheet(source: Path, destination: Path) -> Path:
    """Copy an xlsx and inject a stylesheet openpyxl cannot parse."""
    buffer = BytesIO()
    with (
        zipfile.ZipFile(source) as source_zip,
        zipfile.ZipFile(buffer, "w") as dest_zip,
    ):
        for info in source_zip.infolist():
            payload = source_zip.read(info.filename)
            if info.filename == "xl/styles.xml":
                text = payload.decode("utf-8")
                text = text.replace(
                    '<fills count="2">',
                    '<fills count="3">',
                )
                text = text.replace(
                    "</fills>",
                    f"{_DUPLICATE_GRADIENT_FILL}</fills>",
                )
                payload = text.encode("utf-8")
            dest_zip.writestr(info, payload)
    destination.write_bytes(buffer.getvalue())
    return destination
