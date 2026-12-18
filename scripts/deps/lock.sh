#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
UV="${UV:-.venv/bin/uv}"
COMMON=(--universal --python-version 3.12 --generate-hashes --no-header "$@")
"$UV" pip compile requirements.txt "${COMMON[@]}" -o requirements.lock
"$UV" pip compile requirements.txt "${COMMON[@]}" --torch-backend cpu --emit-index-url -o requirements-cpu.lock
[ -f requirements-dev.lock ] || cp requirements-cpu.lock requirements-dev.lock
"$UV" pip compile requirements-dev.txt "${COMMON[@]}" --torch-backend cpu --emit-index-url -o requirements-dev.lock
"$UV" pip compile requirements-cuda.txt "${COMMON[@]}" -o requirements-cuda.lock
