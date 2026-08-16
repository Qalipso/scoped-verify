"""scoped-verify — narrow-scope verification briefs for AI-agent fan-out.

Turn a pile of audit findings into small, budget-capped verification
prompts (one finding per agent), run them against any model callable with
cheap retries, and aggregate the verdicts into a correction report.
"""
from .briefs import (
    BriefBudgetError,
    BudgetPolicy,
    build_brief,
    build_briefs,
    check_finding,
    estimate_tokens,
    manifest,
)
from .models import (
    CONFIRMED,
    DEFAULT_QUESTION,
    REFUTED,
    UNCLEAR,
    Brief,
    Finding,
    FindingError,
    Verdict,
)
from .runner import run_brief, run_briefs
from .verdicts import UNPARSEABLE, aggregate, parse_verdict, render_report

__version__ = "0.1.0"

__all__ = [
    "Brief",
    "BriefBudgetError",
    "BudgetPolicy",
    "CONFIRMED",
    "DEFAULT_QUESTION",
    "Finding",
    "FindingError",
    "REFUTED",
    "UNCLEAR",
    "UNPARSEABLE",
    "Verdict",
    "aggregate",
    "build_brief",
    "build_briefs",
    "check_finding",
    "estimate_tokens",
    "manifest",
    "parse_verdict",
    "render_report",
    "run_brief",
    "run_briefs",
]
