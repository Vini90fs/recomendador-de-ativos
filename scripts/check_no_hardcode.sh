#!/usr/bin/env bash
# Falha (exit 1) se encontrar nome de ativo ou de instituição em src/, app/, etl/, resources/ ou nos seeds,
# fora do que cada seed de referência (ref_*.csv) pode conter. A lógica está em check_no_hardcode.py (usa o tokenize
# do Python para separar texto de nomes de variável).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -x "$ROOT/.venv/Scripts/python.exe" ]; then PY="$ROOT/.venv/Scripts/python.exe"
elif [ -x "$ROOT/.venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"
else PY="${PYTHON:-python3}"; fi

exec "$PY" "$ROOT/scripts/check_no_hardcode.py" "$@"
