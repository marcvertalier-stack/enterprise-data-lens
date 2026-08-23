# Project overlay — enterprise-data-lens

## Identity

- Product name: **enterprise-data-lens** (Data Inspector)
- Local package: Poetry package `enterprise-data-lens` / import `enterprise_data_lens`
- Dev CLI: `poetry run enterprise-data-lens`

## Business inputs / outputs

- Input: local CSV/XLSX files (runtime under `data/`, gitignored; fixtures under `tests/fixtures/`)
- Output: structured JSON inspection report + human-readable summary (stdout / `--output`)
- No DOCX guides in this prototype

## Playbook mode and packs

See `playbook.yaml` at the root.

- Mode: `prototyping`
- Packs: `git-workflow`, `git-workflow-automation`
- Blocking check: `poetry run pytest`
- Format / lint (pre-commit): `scripts/format_python.sh`, `scripts/lint_python.sh`
- Regen: `python playbook/tools/compiler/generate_playbook.py --clean`

## Playbook status

- `project_status`: starting
- Deferred rules: none

## Module invariants

- Deterministic inspection engine is the source of truth; never transforms source data
- Future LLM layers consume the JSON report only (`inspect_file_as_dict`)
- Who reads raw files: `io/` readers at the pipeline boundary
- Who profiles tables: `detection/` + `profiling/` (no I/O side effects)
