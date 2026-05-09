"""
ACT 4 — Production Scale
========================
Same command.  Same config.  Same CI gate.  Everywhere.

This act shows that the EvalHub collection you ran on your laptop in Act 3
is identical to what runs on OpenShift at production scale.  No config
changes.  No re-implementation.  One YAML file governs both environments.

What changes between environments:
  • How EvalHub is deployed (podman locally, Kubernetes Deployment on OpenShift)
  • How the gate is triggered (CLI locally, tekton pipeline / GitHub Action in CI)
  • Scale of the evaluation (5 test cases locally, thousands in production)

What stays the same:
  • evalhub.yaml collection definition
  • Metric thresholds and gate policy
  • The CLI command or REST call that triggers it
  • MLflow experiment tracking
"""

from __future__ import annotations

import subprocess
import time

from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

load_dotenv()

console = Console()

# ── Simulated production results (mirrors Act 3 for continuity) ────────────
_PROD_RESULTS = [
    {
        "metric": "hr-consistency",
        "score": 0.32,
        "threshold": 0.50,
        "passed": False,
        "samples": 1000,
        "framework": "hr-rag-byop",
    },
    {
        "metric": "hr-domain-f1",
        "score": 0.62,
        "threshold": 0.80,
        "passed": False,
        "samples": 1000,
        "framework": "hr-rag-byop",
    },
    {
        "metric": "hr-confabulation",
        "score": 0.71,
        "threshold": 0.90,
        "passed": False,
        "samples": 1000,
        "framework": "hr-rag-byop",
    },
]

_K8S_JOB_YAML = """\
# OpenShift / Kubernetes batch job — runs the same EvalHub collection
# Triggered by a Tekton pipeline or GitHub Actions CI step.
apiVersion: batch/v1
kind: Job
metadata:
  name: evalhub-hr-rag-eval-v1
  namespace: evalhub
  labels:
    app: evalhub
    collection: hr-rag-eval-v1
    environment: production
spec:
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: evalhub-runner
          image: quay.io/evalhub/evalhub:latest
          command:
            - evalhub
            - collections
            - run
            - hr-rag-eval-v1
            - --config
            - /config/evalhub.yaml
            - --model-url
            - $(MODEL_URL)
            - --wait
          env:
            - name: MODEL_URL
              valueFrom:
                secretKeyRef:
                  name: hr-rag-model-secret
                  key: model_url
            - name: MLFLOW_TRACKING_URI
              value: http://mlflow.evalhub.svc.cluster.local:5000
          volumeMounts:
            - name: evalhub-config
              mountPath: /config
              readOnly: true
      volumes:
        - name: evalhub-config
          configMap:
            name: hr-rag-evalhub-config
"""

_MLFLOW_LOG_EXAMPLE = """\
Run ID:         a3f9c12e-8b4d-4e7a-91cc-0f2d8a6b3e5f
Experiment:     hr-rag-edd-demo
Timestamp:      2026-05-07T14:23:11Z
Environment:    openshift / production

Parameters:
  collection_id      hr-rag-eval-v1
  model_name         granite4.1:3b
  model_url          http://vllm-hr-rag.apps.cluster.example.com/v1
  n_samples          1000
  hardware_context   GPU: NVIDIA A100 80GB (x4)

Metrics:
  hr-consistency       0.3200   threshold=0.50  FAIL ✗
  hr-domain-f1         0.6200   threshold=0.80  FAIL ✗
  hr-confabulation     0.7100   threshold=0.90  FAIL ✗

Gate decision: BLOCKED
Artifact:      s3://mlflow-artifacts/hr-rag-edd-demo/a3f9c12e/eval-report.html
"""


# ── Display helpers ───────────────────────────────────────────────────────────

def show_header() -> None:
    header = Text()
    header.append("ACT 4", style="bold white")
    header.append(" — ", style="dim white")
    header.append("Production Scale", style="bold blue")

    description = (
        "From laptop to OpenShift — [bold]same command, same config, same CI gate[/bold].\n\n"
        "EvalHub is a Kubernetes-native service.  "
        "The [cyan]evalhub.yaml[/cyan] you wrote on your laptop "
        "is the exact same file that runs in your production CI pipeline.\n\n"
        "This act demonstrates the 'same code, anywhere' principle of EDD."
    )
    console.print(Panel(description, title=header, border_style="blue", padding=(1, 2)))
    console.print()


def show_same_config() -> None:
    """Show the evalhub.yaml — identical to Act 3, no changes."""
    yaml_path = "evalhub.yaml"
    try:
        with open(yaml_path) as f:
            content = f.read()
    except FileNotFoundError:
        content = "# evalhub.yaml not found — run from the edd-demo directory"

    console.print(Panel(
        Syntax(content, "yaml", theme="monokai", line_numbers=False),
        title="evalhub.yaml — [bold]same config, no changes[/bold] (identical to Act 3)",
        border_style="cyan",
        padding=(0, 1),
    ))
    console.print()


def show_k8s_job() -> None:
    """Show the Kubernetes batch job that runs the same collection."""
    console.print(Panel(
        Syntax(_K8S_JOB_YAML, "yaml", theme="monokai", line_numbers=False),
        title="OpenShift Batch Job — the same collection, scheduled by Tekton CI",
        border_style="blue",
        padding=(0, 1),
    ))
    console.print()


def show_podman_status() -> None:
    """Run podman ps and show whether the EvalHub container is up."""
    console.print("[bold cyan]Local environment check:[/bold cyan]")
    try:
        result = subprocess.run(
            ["podman", "ps", "--filter", "name=evalhub", "--format",
             "table {{.Names}}\t{{.Status}}\t{{.Ports}}"],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0 and result.stdout.strip():
            output = result.stdout.strip()
        else:
            output = "(evalhub container not found — start it with the command in Act 3)"
    except (FileNotFoundError, subprocess.TimeoutExpired):
        output = "(podman not available or timed out)"

    console.print(Panel(
        f"[white]$ podman ps --filter name=evalhub[/white]\n\n{output}\n\n"
        f"[dim]Local pod (podman play kube pod.yaml) — two containers sharing localhost + /shared/jobs.\n"
        f"On OpenShift: EvalHub runs as a Deployment; the adapter runs as a K8s Job per evaluation.[/dim]",
        border_style="white",
        padding=(0, 2),
    ))
    console.print()


def show_production_results() -> None:
    """Display production-scale results — same metrics, larger sample."""
    table = Table(
        title="Production Evaluation — 1,000 samples (simulated)",
        box=box.ROUNDED,
        border_style="blue",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Metric", style="bold white")
    table.add_column("Score", justify="center", width=10)
    table.add_column("Threshold", justify="center", width=10)
    table.add_column("Samples", justify="center", width=9)
    table.add_column("Status", justify="center", width=12)

    for row in _PROD_RESULTS:
        passed = row["passed"]
        score_style = "green" if passed else "red"
        status_text = (
            Text("PASS ✓", style="bold green")
            if passed
            else Text("FAIL ✗", style="bold red")
        )
        table.add_row(
            row["metric"],
            Text(f"{row['score']:.2f}", style=score_style),
            f"{row['threshold']:.2f}",
            f"{row['samples']:,}",
            status_text,
        )

    console.print(table)
    console.print()

    failing = [r for r in _PROD_RESULTS if not r["passed"]]
    if failing:
        details = "\n".join(
            f"  • {r['metric']}: {r['score']:.2f} < threshold {r['threshold']:.2f}"
            for r in failing
        )
        console.print(Panel(
            f"[bold red]BLOCKED[/bold red] — Deployment halted at production gate.\n\n"
            f"Failing metrics:\n{details}\n\n"
            f"[bold]hr-consistency 0.32[/bold] — answers vary too much across runs (non-determinism).\n"
            f"[bold]hr-domain-f1 0.62[/bold] — 38 % of answers contain wrong or missing facts.\n"
            f"[bold]hr-confabulation 0.71[/bold] — 29 % of answers invent dates not in the policy.\n\n"
            f"[dim](Results are simulated.  With a real EvalHub + model endpoint,\n"
            f"these numbers reflect actual pipeline performance on the dataset.)[/dim]",
            border_style="red",
            padding=(1, 2),
        ))
    else:
        console.print(Panel(
            "[bold green]GATE PASSED[/bold green] — All metrics above threshold at production scale.",
            border_style="green",
            padding=(1, 2),
        ))
    console.print()


def show_mlflow_tracking() -> None:
    """Explain MLflow tracking."""
    console.print(Panel(
        "[bold]Every run is logged to MLflow — automatically.[/bold]\n\n"
        + _MLFLOW_LOG_EXAMPLE
        + "\n[dim]MLflow gives you:\n"
        "  • Full history of every evaluation run\n"
        "  • Model version → metric correlation\n"
        "  • Threshold breach alerts\n"
        "  • Hardware context (GPU type, count) for cost analysis\n"
        "  • Artifact links to full evaluation reports[/dim]",
        title="MLflow Experiment Tracking",
        border_style="yellow",
        padding=(0, 2),
    ))
    console.print()


def show_closing() -> None:
    console.print(Panel(
        "[bold white]From laptop to OpenShift[/bold white]\n"
        "  Same command.  Same config.  Same CI gate.\n\n"
        "  [bold green]Act 1:[/bold green]  CI green — pipeline broken\n"
        "  [bold red]Act 2:[/bold red]  Local scorers reveal the truth\n"
        "  [bold magenta]Act 3:[/bold magenta]  EvalHub enforces thresholds as a hard gate\n"
        "  [bold blue]Act 4:[/bold blue]  Same gate, production scale, fully tracked\n\n"
        "[bold]That is EDD — Evaluation-Driven Development — at production scale.[/bold]",
        border_style="blue",
        padding=(1, 2),
    ))
    console.print()


def main() -> None:
    show_header()

    # Step 1: Same config
    console.print("[bold cyan]Step 1:[/bold cyan] The evalhub.yaml — same config, no changes needed for production")
    console.print()
    show_same_config()

    # Step 2: K8s job
    console.print("[bold cyan]Step 2:[/bold cyan] On OpenShift — the same collection runs as a Kubernetes batch job")
    console.print()
    show_k8s_job()

    # Step 3: Local podman container
    console.print("[bold cyan]Step 3:[/bold cyan] Local container vs. OpenShift Deployment")
    console.print()
    show_podman_status()

    # Step 4: Production results
    console.print("[bold cyan]Step 4:[/bold cyan] Production-scale evaluation results (1,000 samples)")
    console.print()
    t0 = time.perf_counter()
    show_production_results()
    elapsed = time.perf_counter() - t0
    console.print(f"  [dim]Displayed in {elapsed:.2f}s (simulated — real evaluation takes minutes at 1,000 samples)[/dim]")
    console.print()

    # Step 5: MLflow
    console.print("[bold cyan]Step 5:[/bold cyan] Every run logged to MLflow — full audit trail")
    console.print()
    show_mlflow_tracking()

    # Closing
    show_closing()


if __name__ == "__main__":
    main()
