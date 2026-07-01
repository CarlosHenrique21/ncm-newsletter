#!/bin/bash
# Wrapper para execução agendada (launchd/cron) da newsletter de NCM.
# Chama o Python da venv por caminho absoluto — não depende de uv/pyenv/PATH,
# o que o torna seguro no ambiente mínimo do launchd.

set -euo pipefail

PROJECT_DIR="/Users/carloshenrique/Documents/WorkingProjects/BussolaFiscal/ncm-newsletter"
PY="$PROJECT_DIR/.venv/bin/python"
LOG="$PROJECT_DIR/logs/run-$(date +%Y-%m-%d).log"

cd "$PROJECT_DIR"

echo "===== $(date '+%Y-%m-%d %H:%M:%S') iniciando newsletter =====" >> "$LOG"
"$PY" run_daily.py >> "$LOG" 2>&1
echo "===== $(date '+%Y-%m-%d %H:%M:%S') fim =====" >> "$LOG"
