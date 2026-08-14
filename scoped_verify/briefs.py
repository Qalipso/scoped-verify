"""Brief building with mechanical budget enforcement.

The guard lives here, not in prose: a brief that smells like a full-file
dump either gets truncated (default) or rejected (strict mode). Token
estimates use the rough chars/4 heuristic — good enough to catch the
order-of-magnitude mistakes this tool exists to prevent.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from .models import DEFAULT_QUESTION, Brief, Finding

CHARS_PER_TOKEN = 4

# A single evidence item longer than this is almost certainly a pasted file,
# not an excerpt. (The measured anti-pattern shipped ~50k-char outputs.)
RAW_FILE_THRESHOLD_CHARS = 8_000

DEFAULT_MAX_EVIDENCE_ITEM_CHARS = 2_000
DEFAULT_MAX_BRIEF_TOKENS = 20_000
TRUNCATION_MARKER = " …[truncated by scoped-verify]"


class BriefBudgetError(ValueError):
    """Raised in strict mode when a finding violates the narrow-scope budget."""


@dataclass
class BudgetPolicy:
    max_brief_tokens: int = DEFAULT_MAX_BRIEF_TOKENS
    max_evidence_item_chars: int = DEFAULT_MAX_EVIDENCE_ITEM_CHARS
    raw_file_threshold_chars: int = RAW_FILE_THRESHOLD_CHARS
    strict: bool = False


def estimate_tokens(text: str) -> int:
    return (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN


def check_finding(finding: Finding, policy: Optional[BudgetPolicy] = None) -> List[str]:
    """Return a list of human-readable budget violations (empty = clean)."""
    policy = policy or BudgetPolicy()
    violations: List[str] = []
    for i, item in enumerate(finding.evidence):
        if len(item) > policy.raw_file_threshold_chars:
            violations.append(
                f"{finding.id}: evidence[{i}] is {len(item)} chars — this looks like "
                f"a pasted file, not an excerpt (threshold "
                f"{policy.raw_file_threshold_chars}). Replace it with a path:line "
                f"reference in source_refs plus a short excerpt."
            )
        elif len(item) > policy.max_evidence_item_chars:
            violations.append(
                f"{finding.id}: evidence[{i}] is {len(item)} chars "
                f"(cap {policy.max_evidence_item_chars}) — will be truncated."
            )
    for i, ref in enumerate(finding.source_refs):
        if len(ref) > 500 or "\n" in ref:
            violations.append(
                f"{finding.id}: source_refs[{i}] does not look like a path:line "
                f"reference — refs must be pointers, not content."
            )
    rendered = Brief(finding=finding).render_markdown()
    tokens = estimate_tokens(rendered)
    if tokens > policy.max_brief_tokens:
        violations.append(
            f"{finding.id}: rendered brief ≈{tokens} tokens exceeds the "
            f"{policy.max_brief_tokens}-token budget."
        )
    return violations


def build_brief(
    finding: Finding,
    question: str = DEFAULT_QUESTION,
    policy: Optional[BudgetPolicy] = None,
) -> Brief:
    """Build one budget-conforming brief.

    Default mode truncates oversized evidence and records ``truncated=True``.
    Strict mode raises :class:`BriefBudgetError` instead, so a CI gate can
    refuse findings that violate the narrow-scope contract.
    """
    policy = policy or BudgetPolicy()
    if policy.strict:
        violations = check_finding(finding, policy)
        if violations:
            raise BriefBudgetError("; ".join(violations))

    truncated = False
    evidence: List[str] = []
    for item in finding.evidence:
        if len(item) > policy.max_evidence_item_chars:
            evidence.append(item[: policy.max_evidence_item_chars] + TRUNCATION_MARKER)
            truncated = True
        else:
            evidence.append(item)

    trimmed = Finding(
        id=finding.id,
        claim=finding.claim,
        evidence=evidence,
        source_refs=list(finding.source_refs),
        context=finding.context,
    )
    brief = Brief(finding=trimmed, question=question, truncated=truncated)

    tokens = estimate_tokens(brief.render_markdown())
    if tokens > policy.max_brief_tokens:
        raise BriefBudgetError(
            f"{finding.id}: brief is ≈{tokens} tokens even after truncation "
            f"(budget {policy.max_brief_tokens}). Split the finding."
        )
    return brief


def build_briefs(
    findings: Sequence[Finding],
    question: str = DEFAULT_QUESTION,
    policy: Optional[BudgetPolicy] = None,
) -> List[Brief]:
    return [build_brief(f, question=question, policy=policy) for f in findings]


def manifest(briefs: Sequence[Brief]) -> Dict[str, Any]:
    """Per-brief size stats — written next to generated briefs for audit."""
    entries = []
    for b in briefs:
        text = b.render_markdown()
        entries.append(
            {
                "id": b.id,
                "chars": len(text),
                "est_tokens": estimate_tokens(text),
                "truncated": b.truncated,
            }
        )
    return {
        "briefs": entries,
        "total_est_tokens": sum(e["est_tokens"] for e in entries),
    }
