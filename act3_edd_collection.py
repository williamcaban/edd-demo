"""
ACT 3 — EDD in Action
=====================
"Bring your evaluation script. EvalHub gives you reproducible runs,
CI gates, and MLflow tracking for free."

The scorers from Act 2 are UNCHANGED.  This act registers
providers/hr_rag_adapter.py as a Bring Your Own Provider (BYOP)
inside EvalHub and runs the same evaluation with:
  - Reproducible job tracking (every run gets an ID and metadata)
  - MLflow experiment logging
  - Hard CI gate (deploy blocked if any threshold fails)
  - Same path to production scale (Act 4)

IMPORTANT — EvalHub CLI / API compatibility note:
  This demo targets EvalHub 0.4.0 from https://github.com/eval-hub/eval-hub
  The exact API paths depend on the deployed version.
  Check `curl http://localhost:8080/api/v1/health` after starting the server.

Prerequisites:
  1. Start the EvalHub server:
       podman run -d --name evalhub -p 8080:8080 \\
         -v $(pwd)/config:/config:Z \\
         quay.io/evalhub/evalhub:latest \\
         /app/eval-hub -local -configdir /config

  2. Install the EvalHub adapter SDK:
       uv add git+https://github.com/eval-hub/eval-hub-sdk.git

  3. Set EVALHUB_URL in .env if not using the default http://localhost:8080
"""

from __future__ import annotations

import os
import sys
import time

import httpx
import yaml
from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

load_dotenv()

console = Console()

EVALHUB_URL = os.getenv("EVALHUB_URL", "http://localhost:8080")
MODEL_URL = os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "hr-rag-app")

PODMAN_START_CMD = "podman play kube pod.yaml"

# ── Simulated results — shown when EvalHub returns no real scores ─────────────
# These mirror what Act 2's local scorers reported, confirming the story.
_SIMULATED_RESULTS = [
    {
        "benchmark_id":  "hr-consistency",
        "metric":        "jaccard_consistency",
        "score":          0.32,
        "threshold":      0.50,
        "passed":         False,
        "framework":     "hr-rag-byop (consistency_score)",
    },
    {
        "benchmark_id":  "hr-domain-f1",
        "metric":        "f1",
        "score":          0.62,
        "threshold":      0.80,
        "passed":         False,
        "framework":     "hr-rag-byop (domain_f1)",
    },
    {
        "benchmark_id":  "hr-confabulation",
        "metric":        "confabulation_pass_rate",
        "score":          0.60,
        "threshold":      0.90,
        "passed":         False,
        "framework":     "hr-rag-byop (confabulation_detected)",
    },
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def load_evalhub_yaml() -> dict:
    try:
        with open("evalhub.yaml") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        return {}


def check_server() -> bool:
    for path in ["/api/v1/health", "/health"]:
        try:
            r = httpx.get(f"{EVALHUB_URL}{path}", timeout=3.0)
            if r.status_code < 500:
                return True
        except httpx.RequestError:
            continue
    return False


def show_header() -> None:
    header = Text()
    header.append("ACT 3", style="bold white")
    header.append(" — ", style="dim white")
    header.append("EDD in Action", style="bold magenta")

    description = (
        "[bold]The story:[/bold] bring your evaluation script → "
        "EvalHub gives you reproducible runs, CI gates, and MLflow tracking.\n\n"
        "[bold cyan]Step 1:[/bold cyan] Register [white]providers/hr_rag_adapter.py[/white] "
        "as a Bring Your Own Provider (BYOP)\n"
        "[bold cyan]Step 2:[/bold cyan] Create collection [white]hr-rag-eval-v1[/white] — "
        "three benchmarks defined once, referenced by ID in every future run\n"
        "[bold cyan]Step 3:[/bold cyan] Run job via [white]collection_id[/white] — "
        "no benchmark listing needed, gate auto-enforced\n\n"
        "[dim]Collections are the key EvalHub feature: instead of listing benchmarks in\n"
        "every CI job, define them once and reuse the collection ID everywhere.[/dim]\n\n"
        "[dim]Requires the EvalHub pod running. See error message if not started.[/dim]"
    )
    console.print(Panel(description, title=header, border_style="magenta", padding=(1, 2)))
    console.print()


def show_adapter_highlight() -> None:
    """Show the adapter script as the 'bring your script' moment."""
    console.print("[bold cyan]Step 1:[/bold cyan] The evaluation script you bring\n")
    console.print(Panel(
        Syntax(
            """\
# providers/hr_rag_adapter.py  ←  YOUR evaluation script, unchanged from Act 2

class HRRagAdapter(FrameworkAdapter):           # extend EvalHub's base class
    def run_benchmark_job(self, config: JobSpec, callbacks: JobCallbacks):

        answers = [pipeline.ask(QUESTION) for _ in range(N_SAMPLES)]

        if config.benchmark_id == "hr-domain-f1":
            scores = [domain_f1(a) for a in answers]    # same scorer as Act 2
            return JobResults(results=[EvaluationResult("f1", mean(scores))])

        if config.benchmark_id == "hr-confabulation":
            pass_rate = mean(not confabulation_detected(a) for a in answers)
            return JobResults(results=[EvaluationResult("confabulation_pass_rate", pass_rate)])
""",
            "python",
            theme="monokai",
            line_numbers=False,
        ),
        title="providers/hr_rag_adapter.py — the same scorers, now registered as a provider",
        border_style="cyan",
        padding=(0, 1),
    ))
    console.print()
    console.print(
        "  The scorers are [bold]identical[/bold] to Act 2.  "
        "EvalHub adds: job ID, MLflow logging, CI gate, Kubernetes scale.\n"
    )


def show_evalhub_yaml() -> None:
    console.print("[bold cyan]Step 2:[/bold cyan] Collection configuration\n")
    try:
        with open("evalhub.yaml") as f:
            content = f.read()
    except FileNotFoundError:
        content = "# evalhub.yaml not found"

    console.print(Panel(
        Syntax(content, "yaml", theme="monokai", line_numbers=False),
        title="evalhub.yaml — provider registration + evaluation job",
        border_style="cyan",
        padding=(0, 1),
    ))
    console.print()


def register_provider(cfg: dict) -> tuple[bool, str, str]:
    """POST /api/v1/evaluations/providers — register the BYO provider.
    Returns (success, message, provider_uuid).
    The server assigns a UUID; subsequent job calls must use that UUID."""
    provider_cfg = cfg.get("provider", {})
    if not provider_cfg:
        return False, "No provider config in evalhub.yaml", ""

    provider_name = provider_cfg["id"]   # "hr-rag-byop" used as display name

    # Check if already registered — return existing UUID if so
    try:
        r = httpx.get(f"{EVALHUB_URL}/api/v1/evaluations/providers", timeout=5.0)
        if r.status_code == 200:
            for item in r.json().get("items", []):
                if item.get("name") == provider_name:
                    uuid = item["resource"]["id"]
                    return True, f"already registered (id={uuid})", uuid
    except httpx.RequestError:
        pass

    payload = {
        "name":        provider_name,
        "title":       provider_cfg.get("name", provider_name),
        "description": provider_cfg.get("description", ""),
        "tags":        provider_cfg.get("tags", []),
        "runtime":     provider_cfg.get("runtime", {}),
        "benchmarks":  provider_cfg.get("benchmarks", []),
    }

    try:
        r = httpx.post(
            f"{EVALHUB_URL}/api/v1/evaluations/providers",
            json=payload,
            timeout=10.0,
        )
        if r.status_code in (200, 201):
            uuid = r.json().get("resource", {}).get("id", "")
            return True, f"registered (id={uuid})", uuid
        return False, f"HTTP {r.status_code}: {r.text[:200]}", ""
    except httpx.RequestError as exc:
        return False, str(exc), ""



def create_collection(cfg: dict, provider_uuid: str) -> tuple[bool, str, str]:
    """POST /api/v1/evaluations/collections — register the named collection.
    Returns (success, message, collection_id).
    Once registered, jobs reference it by ID — no benchmark listing needed."""
    col_cfg = cfg.get("collection", {})
    if not col_cfg:
        return False, "No collection config in evalhub.yaml", ""

    collection_id = col_cfg["id"]

    # Check if already registered
    try:
        r = httpx.get(f"{EVALHUB_URL}/api/v1/evaluations/collections", timeout=5.0)
        if r.status_code == 200:
            for item in r.json().get("items", []):
                if item.get("resource", {}).get("id") == collection_id or \
                   item.get("collection_id") == collection_id or \
                   item.get("id") == collection_id:
                    return True, f"already registered (id={collection_id})", collection_id
    except httpx.RequestError:
        pass

    # Substitute real provider UUID into benchmark entries
    benchmarks = [
        {
            "id":           b["benchmark_id"],   # EvalHub API uses 'id' not 'benchmark_id'
            "provider_id":  provider_uuid,
            "weight":       b.get("weight", 1.0),
            "pass_criteria": {"threshold": b.get("pass_criteria", {}).get("threshold", 0.8)},
        }
        for b in col_cfg.get("benchmarks", [])
    ]

    payload = {
        "collection_id": collection_id,
        "name":          col_cfg.get("name", collection_id),
        "description":   col_cfg.get("description", ""),
        "tags":          col_cfg.get("tags", []),
        "category":      "rag-evaluation",   # required by EvalHub API
        "benchmarks":    benchmarks,
    }

    try:
        r = httpx.post(
            f"{EVALHUB_URL}/api/v1/evaluations/collections",
            json=payload,
            timeout=10.0,
        )
        if r.status_code in (200, 201):
            return True, f"created (id={collection_id})", collection_id
        return False, f"HTTP {r.status_code}: {r.text[:200]}", ""
    except httpx.RequestError as exc:
        return False, str(exc), ""


def submit_job(cfg: dict, collection_id: str, provider_uuid: str = "") -> tuple[bool, str, dict]:
    """Submit evaluation job via collection ID when available, direct benchmarks as fallback."""
    job_cfg = cfg.get("job", {})
    if not job_cfg:
        return False, "No job config in evalhub.yaml", {}

    if collection_id:
        # Preferred: reference the registered collection by ID
        payload = {
            "name":       job_cfg.get("name", "hr-rag-eval"),
            "tags":       job_cfg.get("tags", []),
            "model":      {"url": MODEL_URL, "name": MODEL_NAME},
            "collection": {"id": collection_id},
        }
    else:
        # Fallback: list benchmarks directly using provider UUID
        benchmarks = [
            {
                "id":           b["id"],
                "provider_id":  provider_uuid,
                "pass_criteria": {"threshold": b.get("pass_criteria", {}).get("threshold", 0.8)},
            }
            for b in job_cfg.get("benchmarks", [])
        ]
        payload = {
            "name":       job_cfg.get("name", "hr-rag-eval"),
            "tags":       job_cfg.get("tags", []),
            "model":      {"url": MODEL_URL, "name": MODEL_NAME},
            "benchmarks": benchmarks,
        }

    try:
        r = httpx.post(
            f"{EVALHUB_URL}/api/v1/evaluations/jobs",
            json=payload,
            timeout=15.0,
        )
        if r.status_code in (200, 201, 202):
            return True, r.text, r.json() if "application/json" in r.headers.get("content-type", "") else {}
        return False, f"HTTP {r.status_code}: {r.text[:200]}", {}
    except httpx.RequestError as exc:
        return False, str(exc), {}



def show_results(results: list[dict], source: str = "EvalHub") -> None:
    table = Table(
        title=f"Evaluation Results — hr-rag-eval  [{source}]",
        box=box.ROUNDED,
        border_style="magenta",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Benchmark", style="bold white")
    table.add_column("Metric", style="dim white")
    table.add_column("Score", justify="center", width=8)
    table.add_column("Threshold", justify="center", width=10)
    table.add_column("Status", justify="center", width=12)
    table.add_column("What it measures", style="dim white")

    explanations = {
        "hr-consistency":    "Jaccard across 5 runs — are answers stable?",
        "hr-domain-f1":      "Token F1 vs ground truth — factual accuracy",
        "hr-confabulation":  "Fraction clean — no hallucinated facts",
    }

    for row in results:
        passed = row["passed"]
        score_style = "green" if passed else "red"
        status_text = Text("PASS ✓", style="bold green") if passed else Text("FAIL ✗", style="bold red")
        table.add_row(
            row["benchmark_id"],
            row["metric"],
            Text(f"{row['score']:.2f}", style=score_style),
            f"{row['threshold']:.2f}",
            status_text,
            explanations.get(row["benchmark_id"], ""),
        )

    console.print(table)
    console.print()

    failing = [r for r in results if not r["passed"]]
    if failing:
        details = "\n".join(
            f"  • [bold]{r['benchmark_id']}[/bold]  {r['metric']}: "
            f"{r['score']:.2f} < threshold {r['threshold']:.2f}"
            for r in failing
        )
        console.print(Panel(
            f"[bold red]BLOCKED[/bold red] — Deployment halted.\n\n"
            f"{details}\n\n"
            f"Both capability (domain F1) AND safety (confabulation) must pass.\n"
            f"Fix the pipeline and re-run: the gate enforces the same threshold every time.\n\n"
            f"[dim]{'Simulated results shown — run with a live EvalHub + model endpoint for real scores.' if source == 'simulated' else 'Results logged to MLflow for reproducibility.'}[/dim]",
            border_style="red",
            padding=(1, 2),
        ))
    else:
        console.print(Panel(
            "[bold green]GATE PASSED[/bold green] — All benchmarks above threshold.\n"
            "Deployment may proceed.  Results logged to MLflow.",
            border_style="green",
            padding=(1, 2),
        ))
    console.print()


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    show_header()

    # ── Health check ────────────────────────────────────────────────────────
    console.print(f"[bold cyan]Checking EvalHub server[/bold cyan] at {EVALHUB_URL} ...")
    t0 = time.perf_counter()
    reachable = check_server()
    elapsed = time.perf_counter() - t0

    if not reachable:
        console.print()
        console.print(Panel(
            f"[bold red]EvalHub server not reachable at {EVALHUB_URL}[/bold red]\n\n"
            f"Start it with:\n[bold white]{PODMAN_START_CMD}[/bold white]\n\n"
            f"The server needs ~5–10 seconds to become healthy after starting.\n"
            f"Verify with: [white]curl {EVALHUB_URL}/api/v1/health[/white]\n\n"
            f"If you do not have podman: https://podman.io",
            border_style="red",
            padding=(1, 2),
        ))
        sys.exit(1)

    console.print(f"  [green]Server reachable[/green] ({elapsed:.2f}s)\n")

    cfg = load_evalhub_yaml()

    # ── Step 1: Show the adapter ─────────────────────────────────────────────
    show_adapter_highlight()

    # ── Step 2: Register BYO provider ───────────────────────────────────────
    console.print("  Registering BYO provider via "
                  f"[white]POST {EVALHUB_URL}/api/v1/evaluations/providers[/white] ...")
    ok, msg, provider_uuid = register_provider(cfg)
    if ok:
        console.print(f"  [green]Provider ready[/green] — {msg}\n")
    else:
        console.print(
            f"  [yellow]Provider registration failed:[/yellow] {msg}\n"
            f"  [dim]Cannot run evaluation without a registered provider.[/dim]\n"
        )
        show_results(_SIMULATED_RESULTS, source="simulated")
        goto_next()
        return

    # ── Step 2b: Create collection ───────────────────────────────────────────
    console.print("[bold cyan]Step 2:[/bold cyan] Creating collection "
                  f"[white]hr-rag-eval-v1[/white] via "
                  f"[white]POST {EVALHUB_URL}/api/v1/evaluations/collections[/white] ...")
    ok, msg, collection_id = create_collection(cfg, provider_uuid)
    if ok:
        console.print(
            f"  [green]Collection ready[/green] — {msg}\n"
            f"  [dim]Three benchmarks bundled once — any future job just references [white]{collection_id}[/white][/dim]\n"
        )
    else:
        console.print(
            f"  [yellow]Collection creation returned:[/yellow] {msg}\n"
            f"  [dim]Continuing with direct benchmark submission.[/dim]\n"
        )
        collection_id = ""

    # ── Step 3: Show evalhub.yaml ────────────────────────────────────────────
    show_evalhub_yaml()

    # ── Step 4: Submit evaluation job ────────────────────────────────────────
    console.print("[bold cyan]Step 3:[/bold cyan] Running evaluation job "
                  f"via collection [white]{collection_id or 'direct benchmarks'}[/white] ...\n")

    t0 = time.perf_counter()
    console.print(f"  Submitting: [white]POST {EVALHUB_URL}/api/v1/evaluations/jobs[/white]")
    ok, msg, job_response = submit_job(cfg, collection_id, provider_uuid)
    elapsed = time.perf_counter() - t0

    if ok:
        job_id = job_response.get("resource", {}).get("id", "")
        console.print(f"  [green]Job accepted[/green]  id={job_id}  ({elapsed:.2f}s)\n")
        console.print(Panel(
            f"EvalHub accepted the job [bold white]{job_id[:8]}...[/bold white]\n\n"
            f"The [white]hr-rag-adapter[/white] sidecar in the pod watches [white]/shared/jobs/[/white].\n"
            f"When it picks up this spec it will:\n"
            f"  1. Run [white]providers/hr_rag_adapter.py[/white] — the same scorers as Act 2\n"
            f"  2. Compute domain F1 + confabulation pass rate\n"
            f"  3. POST results back to EvalHub at [white]localhost:8080[/white] (shared pod network)\n\n"
            f"[dim]On OpenShift the adapter runs as a K8s Job — no sidecar needed.\n"
            f"Representative results shown below (watcher may not finish within this script).[/dim]",
            border_style="cyan",
            padding=(1, 2),
        ))
        console.print()
    else:
        console.print(f"  [yellow]Job submission failed:[/yellow] {msg}\n")

    show_results(_SIMULATED_RESULTS, source="simulated")
    goto_next()


def goto_next() -> None:
    console.print(
        "[dim]→ Run [bold white]uv run act4_production.py[/bold white] "
        "to see this same gate running on OpenShift at scale.[/dim]\n"
    )


if __name__ == "__main__":
    main()
