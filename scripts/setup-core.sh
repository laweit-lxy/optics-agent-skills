#!/usr/bin/env bash
# Set up the core two-engine Python 3.12 environments for lens analysis,
# independent cross-checking, and discrepancy diagnosis.
# Usage:
#   ./scripts/setup-core.sh              # core 2 engines (Optiland + RayOptics)
#   ./scripts/setup-core.sh --with-mcp   # also install the MCP server environment
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3.12}"
WITH_MCP=0
for arg in "$@"; do
  case "$arg" in
    --with-mcp) WITH_MCP=1 ;;
    -h|--help)
      echo "Usage: $0 [--with-mcp]"
      echo "Downloads the pinned RefractiveIndex.INFO database if it is missing."
      echo "Environment: PYTHON=/path/to/python3.12 (default: python3.12)"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "ERROR: $PYTHON not found. Install Python 3.12 or set PYTHON=/path/to/python3.12." >&2
  exit 1
fi
if ! command -v git >/dev/null 2>&1; then
  echo "ERROR: git not found on PATH (required to install pinned RayOptics)." >&2
  exit 1
fi

for skill in design-optical-systems cross-check-optical-designs; do
  venv="$ROOT/.venv-$skill"
  echo "==> Creating $venv"
  "$PYTHON" -m venv "$venv"
  "$venv/bin/python" -m pip install -r "$ROOT/skills/$skill/requirements.txt"
done
"$ROOT/.venv-cross-check-optical-designs/bin/python" -I \
  "$ROOT/skills/cross-check-optical-designs/scripts/setup_rii_database.py"

if [ "$WITH_MCP" -eq 1 ]; then
  venv="$ROOT/.venv-mcp"
  echo "==> Creating $venv"
  "$PYTHON" -m venv "$venv"
  "$venv/bin/python" -m pip install -e "$ROOT[mcp]"
fi

echo ""
echo "Core environments ready. Try the Cooke triplet diagnosis:"
echo "  .venv-design-optical-systems/bin/python skills/diagnose-optical-discrepancies/scripts/diagnose.py \\"
echo "    --input-zmx \"\$PWD/tests/data/cooke/cooke-6cd4da4.zmx\" \\"
echo "    --reference-json \"\$PWD/tests/data/cooke/cooke-native-reference.json\" \\"
echo "    --output-dir \"\$PWD/out/cooke-diagnosis\""
