#!/usr/bin/env bash
# EDD Demo Runner
# ================
# Runs all four acts with simulated typing and pauses between acts.
#
# MODES
#   Interactive (default)
#     Pauses between acts waiting for ENTER. Use during live presentations
#     to control pacing, take questions, and wait for audience.
#
#   Auto  --auto
#     Runs continuously with text narration between acts. No user input.
#     Ideal for asciinema recording:
#       asciinema rec demo.cast -- ./scripts/run-demo.sh --auto
#     Or replay a recording:
#       asciinema play demo.cast
#
# USAGE
#   ./scripts/run-demo.sh               # interactive
#   ./scripts/run-demo.sh --auto        # continuous narration
#   ./scripts/run-demo.sh --auto --fast # continuous, shorter pauses
#
# TIPS
#   - Run ./scripts/reset-demo.sh first to guarantee a clean state
#   - Set terminal font >= 18pt, white-on-dark theme
#   - asciinema rec: TERM=xterm-256color asciinema rec demo.cast --title "EDD Demo"

set -euo pipefail

# ── Options ───────────────────────────────────────────────────────────────────
AUTO=false
FAST=false

for arg in "$@"; do
    case $arg in
        --auto) AUTO=true ;;
        --fast) FAST=true ;;
    esac
done

# Delay tuning
if [ "$FAST" = true ]; then
    TYPE_DELAY=0.03   # seconds per character when typing a command
    PAUSE_SHORT=0.8
    PAUSE_LONG=2.0
    PAUSE_ACT=3.0
else
    TYPE_DELAY=0.05
    PAUSE_SHORT=1.2
    PAUSE_LONG=3.0
    PAUSE_ACT=5.0
fi

# ── Colours ───────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
DIM='\033[2m'
RESET='\033[0m'

# ── Helpers ───────────────────────────────────────────────────────────────────

# Print a separator line
separator() {
    echo ""
    printf "${DIM}%s${RESET}\n" "────────────────────────────────────────────────────────────────"
    echo ""
}

# Simulate typing a command character by character, then run it
type_and_run() {
    local cmd="$1"
    printf "${GREEN}\$${RESET} "
    for ((i=0; i<${#cmd}; i++)); do
        printf "%s" "${cmd:$i:1}"
        sleep "$TYPE_DELAY"
    done
    printf "\n"
    sleep 0.3
    eval "$cmd"
}

# Print narration text (auto mode: with brief delay per line; interactive: instant)
narrate() {
    local text="$1"
    if [ "$AUTO" = true ]; then
        echo ""
        while IFS= read -r line; do
            printf "${CYAN}  ▸ %s${RESET}\n" "$line"
            sleep 0.4
        done <<< "$text"
        echo ""
        sleep "$PAUSE_SHORT"
    else
        echo ""
        while IFS= read -r line; do
            printf "${CYAN}  ▸ %s${RESET}\n" "$line"
        done <<< "$text"
        echo ""
    fi
}

# Act header banner
act_header() {
    local act="$1"
    local title="$2"
    local subtitle="$3"
    echo ""
    printf "${BOLD}${YELLOW}┌──────────────────────────────────────────────────────────────┐${RESET}\n"
    printf "${BOLD}${YELLOW}│  %-60.60s│${RESET}\n" "$act - $title"
    printf "${BOLD}${YELLOW}│  ${DIM}%-60.60s${RESET}${YELLOW}│${RESET}\n" "$subtitle"
    printf "${BOLD}${YELLOW}└──────────────────────────────────────────────────────────────┘${RESET}\n"
    echo ""
    sleep "$PAUSE_SHORT"
}

# Pause: in interactive mode wait for ENTER; in auto mode sleep
pause() {
    local prompt="${1:-Press ENTER to continue to the next act...}"
    if [ "$AUTO" = true ]; then
        sleep "$PAUSE_ACT"
    else
        echo ""
        printf "${DIM}  ↵  %s${RESET}" "$prompt"
        read -r
        echo ""
    fi
}

# ── Pre-flight ────────────────────────────────────────────────────────────────
clear

printf "${BOLD}"
printf "  ╔═══════════════════════════════════════════════════════════════╗\n"
printf "  ║  %-59.59s  ║\n" "Evaluation-Driven Development (EDD)"
printf "  ║  %-59.59s  ║\n" "AI applications that don't lie"
printf "  ╚═══════════════════════════════════════════════════════════════╝\n"
printf "${RESET}"

if [ "$AUTO" = true ]; then
    printf "${DIM}  Mode: AUTO — continuous with narration${RESET}\n"
    if [ "$FAST" = true ]; then
        printf "${DIM}  Speed: FAST${RESET}\n"
    fi
else
    printf "${DIM}  Mode: INTERACTIVE — press ENTER between acts${RESET}\n"
fi
echo ""
sleep "$PAUSE_SHORT"

# Check EvalHub is running for Acts 3 & 4
EVALHUB_URL="${EVALHUB_URL:-http://localhost:8080}"
if curl -sf "${EVALHUB_URL}/api/v1/health" > /dev/null 2>&1; then
    printf "${GREEN}  ✓ EvalHub server healthy at ${EVALHUB_URL}${RESET}\n"
else
    printf "${YELLOW}  ⚠ EvalHub not reachable at ${EVALHUB_URL}${RESET}\n"
    printf "${DIM}    Acts 1 & 2 will run. Act 3 will show an error.${RESET}\n"
    printf "${DIM}    Start it with: ./scripts/reset-demo.sh${RESET}\n"
fi
echo ""

pause "Press ENTER to begin the demo..."

# ═══════════════════════════════════════════════════════════════════════════════
# ACT 1 — THE TDD ILLUSION
# ═══════════════════════════════════════════════════════════════════════════════

act_header "ACT 1" "The TDD Illusion" "CI is green. The AI is wrong."

narrate "We have an HR policy RAG pipeline.
We have tests. Let's run them."

type_and_run "uv run python act1_green_ci.py"

sleep "$PAUSE_SHORT"

narrate "All three tests passed. CI would mark this build GREEN.
But not one test asked whether the answer was correct.
Look at Call 2 and Call 3 — hallucinated dates.
'October 31' and 'November 30' are not in the policy document."

pause "Press ENTER for Act 2 — The Reveal..."

# ═══════════════════════════════════════════════════════════════════════════════
# ACT 2 — THE REVEAL
# ═══════════════════════════════════════════════════════════════════════════════

act_header "ACT 2" "The Reveal" "Three local scorers. No server. No GPU. Under 5 seconds."

narrate "Same pipeline. Three scorers we write ourselves — no infrastructure needed.
Consistency (Jaccard): same question, 5 runs, how similar are the answers?
Domain F1: token overlap with the ground-truth policy answer.
Confabulation: does any answer contain dates not in the source document?"

type_and_run "uv run python act2_reveal.py"

sleep "$PAUSE_SHORT"

narrate "Consistency ~0.3 — answers vary too much run-to-run.
Domain F1 ~0.4 — answers are missing or wrong facts.
Confabulation — at least 1 in 5 answers contains a hallucinated date.
Overall: FAILING. The tests didn't catch any of this. The scorers did.

Act 3 takes these same scorers and enforces them as a CI gate in EvalHub."

pause "Press ENTER for Act 3 — EDD in Action..."

# ═══════════════════════════════════════════════════════════════════════════════
# ACT 3 — EDD IN ACTION
# ═══════════════════════════════════════════════════════════════════════════════

act_header "ACT 3" "EDD in Action" "Bring your scorer. EvalHub runs it. CI gates on the result."

narrate "Same scorer code from Act 2 — unchanged.
Step 1: register it as a Bring Your Own Provider in EvalHub.
Step 2: create collection hr-rag-eval-v1 — three benchmarks defined once,
         referenced by ID in every future CI run.
Step 3: submit a job using the collection ID — no benchmark listing needed."

type_and_run "uv run python act3_edd_collection.py"

sleep "$PAUSE_SHORT"

narrate "Provider registered. Collection created.
Job accepted by EvalHub — every run gets a unique ID for reproducibility.
All three benchmarks below threshold: BLOCKED.
Not by a human reviewer — by the CI gate enforcing the collection's thresholds.

The evalhub.yaml you just saw doesn't change between environments."

pause "Press ENTER for Act 4 — Production Scale..."

# ═══════════════════════════════════════════════════════════════════════════════
# ACT 4 — PRODUCTION SCALE
# ═══════════════════════════════════════════════════════════════════════════════

act_header "ACT 4" "Production Scale" "Same evalhub.yaml. Same collection. OpenShift scale."

narrate "Same evalhub.yaml. No changes.
On OpenShift the adapter runs as a Kubernetes Job — not a sidecar.
1,000 samples instead of 5. Still BLOCKED.
Every run logged to MLflow: reproducible, auditable, comparable."

type_and_run "uv run python act4_production.py"

sleep "$PAUSE_SHORT"

narrate "Three commands took us from a broken pipeline on a laptop
to the same evaluation running at production scale on OpenShift.

uv sync
podman play kube pod.yaml
uv run python act3_edd_collection.py

Same code. Same thresholds. Same gate.
That is EDD — Evaluation-Driven Development."

# ═══════════════════════════════════════════════════════════════════════════════
# CLOSE
# ═══════════════════════════════════════════════════════════════════════════════

separator

printf "${BOLD}  EvalHub${RESET} — because \"Looks good to me\" isn't a benchmark.\n"
echo ""
printf "${DIM}  Demo complete. Questions?\n${RESET}"
echo ""

if [ "$AUTO" = true ]; then
    sleep "$PAUSE_LONG"
fi
