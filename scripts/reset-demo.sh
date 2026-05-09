#!/usr/bin/env bash
# Reset the EDD demo to a clean initial state.
#
# What this script does:
#   - Restarts the EvalHub pod (clears in-memory DB: provider/collection/job registrations reset)
#   - Does NOT remove container images (no re-pulling needed — fast reset)
#   - Does NOT touch Python dependencies or .env
#
# Options:
#   --no-pod   Skip pod restart (use if you only want to re-register in EvalHub)
#   --full     Also remove and re-pull container images (use if image is stale)
#
# Usage:
#   ./scripts/reset-demo.sh           # standard reset (30 seconds)
#   ./scripts/reset-demo.sh --no-pod  # skip pod, reset Python state only
#   ./scripts/reset-demo.sh --full    # tear down images and re-pull

set -euo pipefail

NO_POD=false
FULL=false

for arg in "$@"; do
    case $arg in
        --no-pod) NO_POD=true ;;
        --full)   FULL=true ;;
    esac
done

EVALHUB_URL="${EVALHUB_URL:-http://localhost:8080}"

echo "╔══════════════════════════════════════╗"
echo "║       EDD Demo — Reset Script        ║"
echo "╚══════════════════════════════════════╝"
echo ""

# ── Pod reset ─────────────────────────────────────────────────────────────────
if [ "$NO_POD" = false ]; then
    echo "▸ Stopping pod (images preserved)..."
    podman play kube --down pod.yaml 2>/dev/null || true

    if [ "$FULL" = true ]; then
        echo "▸ --full: removing adapter image for re-pull..."
        podman rmi quay.io/wcabanba/hr-rag-adapter:latest 2>/dev/null || true
        podman rmi quay.io/evalhub/evalhub:latest 2>/dev/null || true
        echo "▸ Re-pulling images..."
        podman pull quay.io/evalhub/evalhub:latest
        podman pull quay.io/wcabanba/hr-rag-adapter:latest
    fi

    echo "▸ Starting fresh pod..."
    podman play kube pod.yaml

    echo "▸ Waiting for EvalHub to be healthy..."
    ATTEMPTS=0
    until curl -sf "${EVALHUB_URL}/api/v1/health" > /dev/null 2>&1; do
        ATTEMPTS=$((ATTEMPTS + 1))
        if [ $ATTEMPTS -ge 20 ]; then
            echo "✗ EvalHub did not become healthy after 20 seconds."
            echo "  Check logs: podman logs evalhub-demo-evalhub"
            exit 1
        fi
        sleep 1
    done
    echo "✓ EvalHub healthy at ${EVALHUB_URL}"
else
    echo "▸ --no-pod: skipping pod restart."
fi

echo ""
echo "══════════════════════════════════════════"
echo "  Demo is reset. Run the acts in order:"
echo ""
echo "  uv run python act1_green_ci.py"
echo "  uv run python act2_reveal.py"
echo "  uv run python act3_edd_collection.py"
echo "  uv run python act4_production.py"
echo ""
echo "  To tear down the pod when done:"
echo "  podman play kube --down pod.yaml"
echo "══════════════════════════════════════════"
