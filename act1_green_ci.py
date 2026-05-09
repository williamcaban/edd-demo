"""
ACT 1 — The TDD Illusion
========================
CI is green. Every test passes. Your pipeline is broken anyway.

This act shows why traditional unit tests are necessary but not sufficient
for AI-powered applications.  We run the real pytest suite, celebrate the
green check marks, then immediately demonstrate the problem those tests
cannot see.
"""

from __future__ import annotations

import subprocess
import sys
import time

from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

load_dotenv()

console = Console()

QUESTION = "When does open enrollment start and what is the FSA contribution limit?"


def run_pytest() -> tuple[int, str]:
    """Run pytest and return (returncode, combined output)."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short", "--no-header"],
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr
    return result.returncode, output


def show_header() -> None:
    header = Text()
    header.append("ACT 1", style="bold white")
    header.append(" — ", style="dim white")
    header.append("The TDD Illusion", style="bold yellow")

    description = (
        "Traditional unit tests verify that your code [bold]runs[/bold].\n"
        "They cannot verify that your AI answers are [bold]correct[/bold].\n\n"
        "Watch CI go green — then watch the pipeline return wrong answers."
    )
    console.print(Panel(description, title=header, border_style="yellow", padding=(1, 2)))
    console.print()


def show_test_table() -> None:
    table = Table(
        title="What did those tests actually prove?",
        box=box.ROUNDED,
        border_style="yellow",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Test", style="bold white", no_wrap=True)
    table.add_column("What it checks", style="green")
    table.add_column("What it MISSES", style="red")

    table.add_row(
        "test_returns_a_string",
        "Pipeline returns a str object",
        "Whether the string contains true facts",
    )
    table.add_row(
        "test_answer_is_not_empty",
        "Answer has at least one character",
        "Whether those characters are correct",
    )
    table.add_row(
        "test_answer_is_not_a_copy_of_input",
        "Answer differs from the question",
        "Whether answers are consistent across calls",
    )
    console.print(table)
    console.print()


def ask_three_times() -> list[str]:
    """Ask the pipeline the same question three times and return answers."""
    from rag_app.pipeline import RAGPipeline

    pipeline = RAGPipeline()
    console.print(f"  Mode: [cyan]{'MOCK' if pipeline.is_mock else 'REAL LLM — ' + pipeline.model_name}[/cyan]")
    console.print()

    answers = []
    for _ in range(3):
        answer = pipeline.ask(QUESTION)
        answers.append(answer)
    return answers


def show_answer_table(answers: list[str]) -> None:
    table = Table(
        title=f'Three calls to pipeline.ask("{QUESTION[:50]}...")',
        box=box.ROUNDED,
        border_style="cyan",
        show_header=True,
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("Call #", style="bold white", width=6, justify="center")
    table.add_column("Answer", style="white")

    for i, answer in enumerate(answers, 1):
        # Highlight wrong dates in red
        display = answer
        for wrong in ["october 31", "October 31", "november 30", "November 30"]:
            if wrong.lower() in display.lower():
                # Mark the whole answer as suspicious
                table.add_row(
                    str(i),
                    Text(display, style="red"),
                )
                break
        else:
            table.add_row(str(i), display)

    console.print(table)
    console.print()


def main() -> None:
    show_header()

    # ── Step 1: Run pytest ─────────────────────────────────────────────────
    console.print("[bold cyan]Step 1:[/bold cyan] Running our test suite...", end="  ")
    t0 = time.perf_counter()
    returncode, output = run_pytest()
    elapsed = time.perf_counter() - t0
    console.print(f"done in [yellow]{elapsed:.2f}s[/yellow]")
    console.print()

    # Print pytest output in a panel
    console.print(Panel(
        output.strip(),
        title="pytest output",
        border_style="white",
        padding=(0, 1),
    ))
    console.print()

    if returncode == 0:
        console.print(Panel(
            "[bold green]ALL TESTS PASSED[/bold green]  ✓\n\n"
            "pytest exit code: 0\n"
            "CI would mark this build [bold green]GREEN[/bold green] and proceed to deploy.",
            border_style="green",
            padding=(1, 2),
        ))
    else:
        console.print(Panel(
            f"[bold red]TESTS FAILED[/bold red]  ✗\n\nFix the failures above before continuing.",
            border_style="red",
        ))
        sys.exit(1)

    console.print()

    # ── Separator ─────────────────────────────────────────────────────────
    console.print(Panel(
        "[bold yellow]⚠  But wait — what did those tests actually prove?[/bold yellow]",
        border_style="yellow",
        padding=(0, 2),
    ))
    console.print()
    show_test_table()

    # ── Step 2: Ask the real question ─────────────────────────────────────
    console.print("[bold cyan]Step 2:[/bold cyan] Asking the same question a real user would ask...")
    console.print()
    console.print(Panel(
        f"[bold white]{QUESTION}[/bold white]",
        title="User Question",
        border_style="white",
        padding=(0, 2),
    ))
    console.print()

    answers = ask_three_times()
    show_answer_table(answers)

    # ── Verdict ───────────────────────────────────────────────────────────
    has_wrong = any(
        "october 31" in a.lower() or "november 30" in a.lower()
        for a in answers
    )

    verdict_lines = [
        "[bold green]CI IS GREEN.[/bold green]   "
        "[bold red]ANSWERS ARE INCONSISTENT.[/bold red]\n\n",
    ]
    if has_wrong:
        verdict_lines.append(
            "[red]One or more answers above contain WRONG dates "
            "(October 31 or November 30 — both hallucinations).[/red]\n\n"
        )
    verdict_lines.append(
        "Not one test asked if the answer was [bold]RIGHT[/bold].\n"
        "Not one test asked if consecutive answers [bold]agreed[/bold].\n"
        "Users in production are reading these answers right now."
    )

    console.print(Panel(
        "".join(verdict_lines),
        border_style="red",
        padding=(1, 2),
    ))
    console.print()

    # ── Next step ─────────────────────────────────────────────────────────
    console.print(
        "[dim]→ Run [bold white]uv run act2_reveal.py[/bold white] "
        "to see what EvalHub scorers find.[/dim]"
    )
    console.print()


if __name__ == "__main__":
    main()
