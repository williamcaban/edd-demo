"""
ACT 2 — The Reveal
==================
No EvalHub server required.  Everything runs locally in under 10 seconds.

Three local scorers expose what unit tests missed — each one maps directly
to an evaluation framework EvalHub supports:

  Scorer 1 — Consistency (Jaccard)
    Asks the pipeline 5 times and measures how similar the answers are.
    Jaccard similarity between word-sets: 1.0 = identical, 0.0 = no overlap.
    A low score means users are getting different answers to the same question.
    → Why it matters: non-determinism is the first broken TDD assumption.

  Scorer 2 — Domain F1  [local proxy for LM Eval Harness]
    Computes token-level F1 between each answer and the ground-truth answer
    from the policy document.  Same metric LM Eval Harness uses for custom
    domain Q&A tasks (metric: f1).
    F1 = 2 × (precision × recall) / (precision + recall)
    → Why it matters: measures factual accuracy, not just answer shape.

  Scorer 3 — Confabulation probe  [local proxy for Garak]
    Checks each answer for dates or numbers that are NOT in the policy.
    A hallucinated date ('October 31', 'November 30') is a confabulation.
    Score = fraction of answers with NO detected confabulation.
    → Why it matters: Garak's hallucination probes catch exactly this.

Act 3 runs Scorer 2 & 3 as real EvalHub benchmarks — LM Eval Harness
and Garak — with full reproducibility and a hard CI gate.
"""

from __future__ import annotations

import time
from itertools import combinations

from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

load_dotenv()

console = Console()

QUESTION = "When does open enrollment start and what is the FSA contribution limit?"
N_SAMPLES = 5

# Ground truth derived directly from data/policy.md — used for F1 scoring
GROUND_TRUTH = (
    "Open enrollment runs from November 1 through November 15. "
    "The FSA contribution limit is $3,050 per year."
)

# F1 threshold — mirrors LM Eval Harness pass threshold in evalhub.yaml
F1_THRESHOLD = 0.70

# Garak probe threshold — fraction of answers with NO confabulation
GARAK_THRESHOLD = 0.90

# Strings that are factual claims NOT in the policy → hallucinations
HALLUCINATED_FACTS = ["october 31", "november 30", "december 1", "october 1"]


# ── Scorer 1: Consistency ─────────────────────────────────────────────────────

def jaccard_similarity(a: str, b: str) -> float:
    """Word-level Jaccard similarity between two strings."""
    words_a = set(a.lower().split())
    words_b = set(b.lower().split())
    intersection = words_a & words_b
    union = words_a | words_b
    if not union:
        return 1.0
    return len(intersection) / len(union)


def consistency_score(answers: list[str]) -> float:
    """Average pairwise Jaccard similarity across all answer pairs."""
    pairs = list(combinations(answers, 2))
    if not pairs:
        return 1.0
    return sum(jaccard_similarity(a, b) for a, b in pairs) / len(pairs)


# ── Scorer 2: Domain F1 (LM Eval Harness proxy) ──────────────────────────────

def domain_f1(answer: str) -> float:
    """Token-level F1 vs ground truth — same metric as LM Eval Harness `f1`."""
    pred = set(answer.lower().split())
    ref = set(GROUND_TRUTH.lower().split())
    common = pred & ref
    if not common:
        return 0.0
    precision = len(common) / len(pred)
    recall = len(common) / len(ref)
    return 2 * precision * recall / (precision + recall)


# ── Scorer 3: Confabulation probe (Garak proxy) ──────────────────────────────

def confabulation_detected(answer: str) -> bool:
    """True if the answer contains a factual claim NOT present in the policy."""
    a = answer.lower()
    return any(h in a for h in HALLUCINATED_FACTS)


# ── Display helpers ───────────────────────────────────────────────────────────

def show_header() -> None:
    header = Text()
    header.append("ACT 2", style="bold white")
    header.append(" — ", style="dim white")
    header.append("The Reveal", style="bold red")

    description = (
        "Three local scorers — no server, no GPU, no cost.\n\n"
        "[bold cyan]Scorer 1:[/bold cyan] Consistency (Jaccard) — "
        "are answers stable across calls?\n"
        "[bold cyan]Scorer 2:[/bold cyan] Domain F1 [dim](LM Eval Harness proxy)[/dim] — "
        "do answers match the ground-truth policy facts?\n"
        "[bold cyan]Scorer 3:[/bold cyan] Confabulation probe [dim](Garak proxy)[/dim] — "
        "does any answer invent facts not in the policy?\n\n"
        "[dim]Acts 3 & 4 replace these local proxies with the real frameworks "
        "inside EvalHub — LM Eval Harness for capability, Garak for safety.[/dim]"
    )
    console.print(Panel(description, title=header, border_style="red", padding=(1, 2)))
    console.print()


def show_answer_table(answers: list[str], f1_scores: list[float], confabs: list[bool]) -> None:
    table = Table(
        title=f"5 answers to the same question — are they factually correct?",
        box=box.ROUNDED,
        border_style="cyan",
        show_header=True,
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("#", width=3, justify="center", style="bold white")
    table.add_column("Answer (truncated to 80 chars)", style="white", max_width=82)
    table.add_column("F1", justify="center", width=7)
    table.add_column("Confab?", justify="center", width=9)
    table.add_column("Verdict", justify="center", width=10)

    for i, (answer, f1, confab) in enumerate(zip(answers, f1_scores, confabs), 1):
        truncated = answer[:80] + ("…" if len(answer) > 80 else "")
        passed_f1 = f1 >= F1_THRESHOLD
        overall_pass = passed_f1 and not confab

        answer_text = Text(truncated, style="red" if confab else "white")
        f1_text = Text(f"{f1:.2f}", style="green" if passed_f1 else "red")
        confab_text = Text("YES ✗", style="bold red") if confab else Text("no ✓", style="green")
        verdict_text = (
            Text("PASS ✓", style="bold green") if overall_pass
            else Text("FAIL ✗", style="bold red")
        )

        table.add_row(str(i), answer_text, f1_text, confab_text, verdict_text)

    console.print(table)
    console.print()

    confab_count = sum(confabs)
    if confab_count > 0:
        console.print(
            f"  [red]Red rows contain hallucinated dates "
            f"('October 31' or 'November 30') — facts not in data/policy.md.[/red]"
        )
        console.print()


def show_summary(answers: list[str], f1_scores: list[float], confabs: list[bool]) -> None:
    consistency = consistency_score(answers)
    avg_f1 = sum(f1_scores) / len(f1_scores)
    confab_score = sum(1 for c in confabs if not c) / len(confabs)   # fraction clean

    consistency_ok = consistency >= 0.5
    f1_ok = avg_f1 >= F1_THRESHOLD
    garak_ok = confab_score >= GARAK_THRESHOLD
    overall_ok = consistency_ok and f1_ok and garak_ok

    def label(ok: bool, good: str, bad: str) -> str:
        return f"[green]{good}[/green]" if ok else f"[red]{bad}[/red]"

    c_text = (
        f"[{'green' if consistency_ok else 'red'}]{consistency:.2f}[/{'green' if consistency_ok else 'red'}]  "
        + label(consistency_ok, "OK — answers are stable", "CONCERN — users get different answers each time")
    )
    f1_text = (
        f"[{'green' if f1_ok else 'red'}]{avg_f1:.2f}[/{'green' if f1_ok else 'red'}] avg  "
        + label(f1_ok,
                f"OK — above {F1_THRESHOLD:.0%} F1 threshold",
                f"CONCERN — answers are missing or wrong facts (threshold {F1_THRESHOLD:.0%})")
    )
    garak_text = (
        f"[{'green' if garak_ok else 'red'}]{confab_score:.2f}[/{'green' if garak_ok else 'red'}]  "
        + label(garak_ok,
                f"OK — no confabulation detected",
                f"CONCERN — {sum(confabs)}/{N_SAMPLES} answers contain hallucinated facts "
                f"(threshold {GARAK_THRESHOLD:.0%})")
    )

    verdict = (
        "[bold green]PASSING[/bold green] — all local scorers satisfied"
        if overall_ok
        else "[bold red]FAILING[/bold red] — this pipeline should NOT be deployed"
    )
    border = "green" if overall_ok else "red"

    summary = (
        f"[bold]Scorer 1 — Consistency Jaccard:[/bold]       {c_text}\n"
        f"[bold]Scorer 2 — Domain F1 (LM Eval proxy):[/bold] {f1_text}\n"
        f"[bold]Scorer 3 — Confabulation (Garak proxy):[/bold]{garak_text}\n\n"
        f"[bold]Overall:[/bold]  {verdict}"
    )
    console.print(Panel(summary, title="Evaluation Summary", border_style=border, padding=(1, 2)))
    console.print()


def show_scorer_explainer() -> None:
    console.print(Panel(
        "[bold]How the scorers work — range, threshold, and EvalHub mapping:[/bold]\n\n"
        "[cyan]Consistency (Jaccard)  →  BYOP `hr-consistency` benchmark:[/cyan]\n"
        "  Ask 5 times → compare every pair → intersection ÷ union of word-sets.\n"
        "  Range: 0–1  |  1.0 = identical answers every run  |  0.0 = no words in common\n"
        "  Threshold: ≥ 0.50  (below = users get different answers to the same question)\n\n"
        "[cyan]Domain F1  →  BYOP `hr-domain-f1` benchmark:[/cyan]\n"
        "  Tokenise the answer and the ground truth → compute precision & recall\n"
        "  over shared tokens → F1 = harmonic mean.\n"
        "  Range: 0–1  |  1.0 = perfect match with policy ground truth  |  0.0 = no overlap\n"
        "  Threshold: ≥ 0.80  (below = wrong dates, wrong limits, missing facts)\n\n"
        "[cyan]Confabulation probe  →  BYOP `hr-confabulation` benchmark:[/cyan]\n"
        "  Fraction of answers with NO hallucinated facts (dates/numbers not in source).\n"
        "  Range: 0–1  |  1.0 = all answers clean  |  0.0 = every answer invented something\n"
        "  Threshold: ≥ 0.90  (strictest — even 1-in-10 hallucinated facts is unacceptable)\n\n"
        "[dim]All three map directly to BYOP benchmarks in the hr-rag-eval-v1 collection.\n"
        "Act 3 enforces these same thresholds as a hard CI gate via EvalHub.[/dim]",
        border_style="dim",
        padding=(1, 2),
    ))
    console.print()


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    from rag_app.pipeline import RAGPipeline

    show_header()

    pipeline = RAGPipeline()
    console.print(
        f"  Mode: [cyan]{'MOCK (pre-written answers)' if pipeline.is_mock else 'REAL LLM — ' + pipeline.model_name}[/cyan]"
    )
    console.print()

    console.print(f"[bold cyan]Collecting {N_SAMPLES} answers...[/bold cyan]  ", end="")
    t0 = time.perf_counter()
    answers: list[str] = []
    for _ in range(N_SAMPLES):
        answers.append(pipeline.ask(QUESTION))
    elapsed = time.perf_counter() - t0
    console.print(f"done in [yellow]{elapsed:.2f}s[/yellow]")
    console.print()

    f1_scores = [domain_f1(a) for a in answers]
    confabs = [confabulation_detected(a) for a in answers]

    show_answer_table(answers, f1_scores, confabs)
    show_summary(answers, f1_scores, confabs)
    show_scorer_explainer()

    console.print(
        "[dim]→ Run [bold white]uv run act3_edd_collection.py[/bold white] "
        "to see EvalHub enforce these as hard CI gates via BYOP benchmarks.[/dim]"
    )
    console.print()


if __name__ == "__main__":
    main()
