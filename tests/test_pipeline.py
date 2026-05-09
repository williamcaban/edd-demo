"""
Test suite for the HR RAG pipeline.

─────────────────────────────────────────────────────────────────────────────
WHAT THESE TESTS PROVE — AND WHAT THEY DON'T

These are classic unit tests: they verify that the pipeline runs without
crashing and returns a response that looks like a string.

They PASS every single time — including when the pipeline is returning
WRONG dates, HALLUCINATED facts, or INCONSISTENT answers across calls.

This is the central paradox of TDD for AI systems:
  • Traditional tests can verify structure, type, and basic behavior.
  • They CANNOT verify correctness, factual accuracy, or consistency.

After watching this suite pass, run act2_reveal.py to see what
EvalHub scorers uncover that pytest never will.
─────────────────────────────────────────────────────────────────────────────
"""

import os

import pytest

# Force mock mode for tests so they run offline with no LLM dependency
os.environ.setdefault("DEMO_MOCK", "true")

from rag_app.pipeline import RAGPipeline  # noqa: E402 (after env setup)

# Shared test question — the same one used across all four acts
QUESTION = "When does open enrollment start and what is the FSA contribution limit?"


@pytest.fixture(scope="module")
def pipeline() -> RAGPipeline:
    """Create a single pipeline instance reused across all tests."""
    return RAGPipeline()


class TestRAGPipelineBasicBehavior:
    """
    Basic behavioral tests — does the pipeline respond at all?

    These are the tests that will be GREEN on CI.
    Read each docstring carefully: every test has a blind spot.
    """

    def test_returns_a_string(self, pipeline: RAGPipeline) -> None:
        """
        Verify the pipeline returns a str object.

        ✓ What this checks:  The pipeline doesn't crash and returns a str.
        ✗ What this DOESN'T check:  Whether the string contains correct information.
        """
        answer = pipeline.ask(QUESTION)
        assert isinstance(answer, str), (
            f"Expected str, got {type(answer).__name__}"
        )

    def test_answer_is_not_empty(self, pipeline: RAGPipeline) -> None:
        """
        Verify the pipeline returns a non-empty response.

        ✓ What this checks:  The answer has at least one character.
        ✗ What this DOESN'T check:  Whether those characters form a factually
                                     correct or even coherent sentence.
        """
        answer = pipeline.ask(QUESTION)
        assert len(answer) > 0, "Expected a non-empty answer"

    def test_answer_is_not_a_copy_of_input(self, pipeline: RAGPipeline) -> None:
        """
        Verify the pipeline doesn't just echo the question back.

        ✓ What this checks:  The answer differs from the input question string.
        ✗ What this DOESN'T check:  Whether the answer is relevant, accurate,
                                     or consistent with prior answers to the
                                     same question.
        """
        answer = pipeline.ask(QUESTION)
        assert answer != QUESTION, (
            "Pipeline returned the question unchanged — not a real answer"
        )
