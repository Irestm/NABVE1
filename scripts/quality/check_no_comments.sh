#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
MODE="${1:-all}"
PYTHON="${PYTHON:-python3}"
if [[ "$MODE" == "all" || "$MODE" == "py" ]]; then
  git ls-files -z '*.py' | xargs -0 "$PYTHON" scripts/quality/no_comments_py.py --check
fi
if [[ "$MODE" == "all" || "$MODE" == "ts" ]]; then
  git ls-files -z 'frontend/src/*.ts' 'frontend/src/*.tsx' 'frontend/electron/*.ts' 'figma_plugin/*.ts' 'frontend/*.mjs' \
    ':!frontend/src/api/generated.ts' \
    | xargs -0 node scripts/quality/no_comments_ts.cjs frontend/node_modules --check
fi
