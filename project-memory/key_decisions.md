# Key decisions

## 2026-07-29 — Data Inspector MVP stack and posture
- **Decision:** Runtime stack is pandas + openpyxl + PyYAML + argparse; public CLI remains `enterprise-data-lens`. Type detection is diagnostic-only and never writes/transforms source data. The tool is a read-only inspector outside any `raw→structured→…` pipeline.
- **Context:** Greenfield MVP for local deterministic CSV/XLSX quality diagnosis before analysis/development.
- **Consequences:** Dependencies managed via Poetry; future LLM layers consume the JSON report only; no automatic cleaning/correction in this tool.
