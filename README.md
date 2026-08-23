# enterprise-data-lens

Deterministic local tool to inspect business CSV/XLSX files before analysis or
application development. It never transforms or corrects data: it only produces
a factual structured diagnosis.

## Requirements

- Python 3.12+
- [Poetry](https://python-poetry.org/)

## Install

```bash
poetry install
```

## Inspect a file

```bash
poetry run enterprise-data-lens inspect ventes.xlsx
poetry run enterprise-data-lens inspect ventes.xlsx --config inspector.yaml
poetry run enterprise-data-lens inspect ventes.xlsx --columns-config columns.yaml
poetry run enterprise-data-lens inspect ventes.csv --output report.json
```

XLSX files are read with openpyxl. If the workbook stylesheet is invalid
(a common vendor-Excel defect), the reader falls back to calamine for cell
values. Merged ranges and native Excel tables are then omitted from the
report.

Optional primary-key configuration (`inspector.yaml`):

```yaml
primary_key:
  columns:
    - store_id
    - date
```

Optional columns-scope configuration (`columns.yaml`). When this file is
passed, only matching sheets are inspected and only the listed columns are
profiled. Other sheets and columns are ignored. A declared column that is
absent from the file is reported as `declared_column_missing`. Without this
file, the inspector keeps its current full-file behaviour.

```yaml
sheets:
  Sales:
    columns:
      - store_id
      - amount
  "[0-9][0-9]-2026":
    columns:
      - Code
      - CA HT
```

Sheet names accept `fnmatch` globs. For CSV, use the sheet name `csv`.
When this file is passed, the header row is the first of the first 20 rows
that contains every declared column name (extra cells ignored). If no such
row exists, inspection falls back to the usual table detector.

The JSON report is the reference output and contains:

```json
{
  "file": {},
  "sheets": [],
  "tables": [],
  "issues": [],
  "summary": {}
}
```

A human-readable summary is printed to stdout from the same report.

## Python library

```python
from enterprise_data_lens import inspect_file, inspect_file_as_dict

report = inspect_file(
    "ventes.xlsx",
    config="inspector.yaml",
    columns_config="columns.yaml",
)
payload = inspect_file_as_dict("ventes.csv")
```

`inspect_file_as_dict()` returns the stable JSON-ready payload. A future LLM
layer can interpret that payload; the deterministic engine remains the source
of truth.

## Tests

```bash
poetry run pytest
```

## Git workflow

This project uses the playbook packs `git-workflow` and `git-workflow-automation`.

```bash
# once per clone
git config core.hooksPath .githooks

# start a change from develop
playbook/tools/git/new_worktree.sh feature <name>

# publish the change branch
playbook/tools/git/publish.sh feature/<name>

# integrate into develop (runs poetry run pytest first)
playbook/tools/git/finish.sh feature <name>
```

Pre-commit enforces `feature/*` | `fix/*` | `release/*` branch names and runs
Python format/lint on staged `.py` files via `scripts/format_python.sh` and
`scripts/lint_python.sh`.

## Layout

```
src/enterprise_data_lens/
tests/
tests/fixtures/
playbook/               # submodule, branch develop
.githooks/
```
