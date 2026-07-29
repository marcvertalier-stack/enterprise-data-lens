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
poetry run enterprise-data-lens inspect ventes.csv --output report.json
```

Optional configuration example (`inspector.yaml`):

```yaml
primary_key:
  columns:
    - store_id
    - date
```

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

report = inspect_file("ventes.xlsx", config="inspector.yaml")
payload = inspect_file_as_dict("ventes.csv")
```

`inspect_file_as_dict()` returns the stable JSON-ready payload. A future LLM
layer can interpret that payload; the deterministic engine remains the source
of truth.

## Tests

```bash
poetry run pytest
```

## Layout

```
src/enterprise_data_lens/
tests/
tests/fixtures/
```
