#!/usr/bin/env sh
# Format staged Python files only (used by generated pre-commit via format_command).
set -eu
py_files=""
for path in "$@"; do
  case "$path" in
    *.py) py_files="$py_files $path" ;;
  esac
done
[ -z "$py_files" ] && exit 0
# shellcheck disable=SC2086
poetry run ruff format $py_files
