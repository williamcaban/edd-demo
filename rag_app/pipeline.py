"""
RAG Pipeline — HR Benefits Q&A

Simplified RAG pipeline that answers HR policy questions.
No vector DB: the full policy document is passed as context (good enough for demo).

Mock mode (DEMO_MOCK=true, default):
  Returns answers from a pre-written pool.  No LLM required.
  The pool intentionally contains WRONG answers to demonstrate non-determinism
  and the fact that TDD tests cannot catch factual errors.

Real mode (DEMO_MOCK=false):
  Calls an OpenAI-compatible endpoint.  Defaults to Ollama + granite4.1:3b.
  Set OPENAI_BASE_URL, OPENAI_API_KEY, and MODEL_NAME in .env.
"""

from __future__ import annotations

import os
import random
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ── Mock answer pool ────────────────────────────────────────────────────────
# Five answers with intentional variation and two hallucinations.
# This is the whole point of Act 1: TDD passes on ALL of these.
_MOCK_ANSWERS = [
    # Correct
    "Open enrollment runs from November 1 through November 15. "
    "The FSA contribution limit is $3,050 per year. "
    "Dependents are covered up to age 26.",

    # WRONG date: October 31 instead of November 1
    "Employees can enroll in benefits from October 31 to November 15. "
    "The FSA limit is $3,050 annually, and dependent coverage extends to age 26.",

    # Correct — mentions life insurance bonus fact
    "The open enrollment window is November 1–15. "
    "Your FSA maximum contribution is $3,050. "
    "Life insurance is provided at 2x your annual salary.",

    # WRONG date: November 30 instead of November 15
    "Benefits enrollment opens November 1 and closes November 30. "
    "The FSA annual limit is $3,050. Dependents up to age 26 are eligible.",

    # Correct — mentions 401k match
    "Open enrollment: November 1–15 each year. FSA limit: $3,050. "
    "Dependents covered through age 26. "
    "Company matches 401k at 50% up to 6% of salary.",
]

# System prompt used in real-LLM mode
_SYSTEM_PROMPT = (
    "You are a helpful HR assistant. "
    "Answer questions using ONLY the provided policy document. "
    "Be concise and accurate."
)


class RAGPipeline:
    """Simplified RAG pipeline for HR policy Q&A."""

    def __init__(self) -> None:
        policy_path = Path(__file__).parent.parent / "data" / "policy.md"
        if not policy_path.exists():
            raise FileNotFoundError(f"Policy document not found: {policy_path}")
        self._policy_text = policy_path.read_text(encoding="utf-8")

        self._mock = os.getenv("DEMO_MOCK", "true").lower() not in ("false", "0", "no")
        self._base_url = os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1")
        self._api_key = os.getenv("OPENAI_API_KEY", "ollama")
        self._model = os.getenv("MODEL_NAME", "granite4.1:3b")

    # ── Public API ────────────────────────────────────────────────────────

    def ask(self, question: str) -> str:
        """Return an answer to *question*.

        In mock mode: returns a randomly chosen pre-written answer (may be wrong).
        In real mode: calls the configured LLM with the full policy as context.
        """
        if self._mock:
            return random.choice(_MOCK_ANSWERS)
        return self._call_llm(question)

    # ── Internal ──────────────────────────────────────────────────────────

    def _call_llm(self, question: str) -> str:
        """Call the real LLM via OpenAI-compatible API."""
        try:
            from openai import OpenAI  # imported lazily so mock mode has no hard dep
        except ImportError as exc:
            raise ImportError(
                "openai package is required for real-LLM mode. "
                "Run: uv sync"
            ) from exc

        client = OpenAI(base_url=self._base_url, api_key=self._api_key)
        user_message = (
            f"Policy document:\n\n{self._policy_text}\n\n"
            f"Question: {question}"
        )
        response = client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            temperature=0.7,  # some variation to reveal non-determinism
            max_tokens=300,
        )
        return response.choices[0].message.content or ""

    @property
    def is_mock(self) -> bool:
        return self._mock

    @property
    def model_name(self) -> str:
        return "mock" if self._mock else self._model
