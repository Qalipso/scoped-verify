"""Data model for narrow-scope verification.

One Finding -> one Brief -> one Verdict. A brief never carries the whole
audit output or full source files; that restriction is the entire point —
see README, "Why this exists".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

CONFIRMED = "confirmed"
REFUTED = "refuted"
UNCLEAR = "unclear"
VERDICT_VALUES = (CONFIRMED, REFUTED, UNCLEAR)

DEFAULT_QUESTION = (
    "Is this finding correct as stated? Judge only the claim above — "
    "do not re-analyze the wider system."
)


class FindingError(ValueError):
    """Raised when a finding is structurally invalid."""


@dataclass
class Finding:
    """A single claim to verify, with its supporting evidence.

    ``evidence`` items are short excerpts (a line, a symptom, a number) —
    never whole files. ``source_refs`` are ``path:line`` pointers the
    verifier may cite but is not expected to expand.
    """

    id: str
    claim: str
    evidence: List[str] = field(default_factory=list)
    source_refs: List[str] = field(default_factory=list)
    context: str = ""

    def __post_init__(self) -> None:
        if not self.id or not str(self.id).strip():
            raise FindingError("finding requires a non-empty 'id'")
        if not self.claim or not str(self.claim).strip():
            raise FindingError(f"finding {self.id!r} requires a non-empty 'claim'")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Finding":
        if not isinstance(data, dict):
            raise FindingError(f"finding must be an object, got {type(data).__name__}")

        def as_list(key: str) -> List[str]:
            value = data.get(key, [])
            if isinstance(value, str):  # a lone string is a common, benign mistake
                return [value]
            if not isinstance(value, list):
                raise FindingError(
                    f"finding {data.get('id', '?')!r}: '{key}' must be an array "
                    f"of strings, got {type(value).__name__}"
                )
            return [str(item) for item in value]

        return cls(
            id=str(data.get("id", "")),
            claim=str(data.get("claim", "")),
            evidence=as_list("evidence"),
            source_refs=as_list("source_refs"),
            context=str(data.get("context", "")),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "claim": self.claim,
            "evidence": list(self.evidence),
            "source_refs": list(self.source_refs),
            "context": self.context,
        }


@dataclass
class Brief:
    """A rendered, budget-checked verification prompt for one finding."""

    finding: Finding
    question: str = DEFAULT_QUESTION
    truncated: bool = False

    @property
    def id(self) -> str:
        return self.finding.id

    def render_markdown(self) -> str:
        lines = [f"# Verification brief — {self.finding.id}", ""]
        lines.append(
            "You are verifying ONE finding. Do not re-analyze the whole system, "
            "do not request additional files."
        )
        lines += ["", "## Claim", self.finding.claim]
        if self.finding.context:
            lines += ["", "## Context", self.finding.context]
        if self.finding.evidence:
            lines += ["", "## Evidence on file"]
            lines += [f"- {item}" for item in self.finding.evidence]
        if self.finding.source_refs:
            lines += ["", "## Source references (cite, do not expand)"]
            lines += [f"- {ref}" for ref in self.finding.source_refs]
        lines += [
            "",
            "## Your task",
            self.question,
            "",
            "Reply in exactly this format:",
            "VERDICT: confirmed | refuted | unclear",
            "REASON: <one or two sentences>",
        ]
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "finding": self.finding.to_dict(),
            "question": self.question,
            "truncated": self.truncated,
        }


@dataclass
class Verdict:
    """Parsed outcome of one verification call."""

    finding_id: str
    verdict: str
    reason: str = ""
    attempts: int = 1
    raw: str = ""

    def __post_init__(self) -> None:
        if self.verdict not in VERDICT_VALUES:
            raise ValueError(
                f"verdict must be one of {VERDICT_VALUES}, got {self.verdict!r}"
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "finding_id": self.finding_id,
            "verdict": self.verdict,
            "reason": self.reason,
            "attempts": self.attempts,
        }
