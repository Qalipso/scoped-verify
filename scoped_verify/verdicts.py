"""Tolerant verdict parsing and aggregation."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Sequence

from .models import CONFIRMED, REFUTED, UNCLEAR, VERDICT_VALUES, Verdict

_VERDICT_RE = re.compile(
    r"verdict\s*[:=]\s*\**\s*(confirmed|refuted|unclear)", re.IGNORECASE
)
_REASON_RE = re.compile(r"reason\s*[:=]\s*(.+)", re.IGNORECASE)
_YESNO_RE = re.compile(r"^\s*\**\s*(yes|no)\b[.,:!]?\s*(.*)", re.IGNORECASE | re.DOTALL)


def parse_verdict(finding_id: str, response: str, attempts: int = 1) -> Verdict:
    """Parse a model response into a Verdict.

    Accepts, in order of preference:
    1. ``VERDICT: confirmed|refuted|unclear`` (+ optional ``REASON: …``)
    2. a JSON object with ``verdict``/``reason`` keys
    3. a leading ``Yes``/``No`` (mapped to confirmed/refuted)

    Anything unparseable becomes ``unclear`` — never a fabricated pass.
    """
    text = (response or "").strip()

    m = _VERDICT_RE.search(text)
    if m:
        reason_m = _REASON_RE.search(text)
        return Verdict(
            finding_id=finding_id,
            verdict=m.group(1).lower(),
            reason=reason_m.group(1).strip() if reason_m else "",
            attempts=attempts,
            raw=text,
        )

    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        data = None
    if isinstance(data, dict):
        verdict = str(data.get("verdict", "")).lower().strip()
        if verdict in VERDICT_VALUES:
            return Verdict(
                finding_id=finding_id,
                verdict=verdict,
                reason=str(data.get("reason", "")).strip(),
                attempts=attempts,
                raw=text,
            )

    m = _YESNO_RE.match(text)
    if m:
        verdict = CONFIRMED if m.group(1).lower() == "yes" else REFUTED
        return Verdict(
            finding_id=finding_id,
            verdict=verdict,
            reason=m.group(2).strip()[:500],
            attempts=attempts,
            raw=text,
        )

    return Verdict(
        finding_id=finding_id,
        verdict=UNCLEAR,
        reason="unparseable response",
        attempts=attempts,
        raw=text,
    )


def aggregate(verdicts: Sequence[Verdict]) -> Dict[str, Any]:
    counts = {v: 0 for v in VERDICT_VALUES}
    for v in verdicts:
        counts[v.verdict] += 1
    return {
        "total": len(verdicts),
        "counts": counts,
        "corrections": [
            {"finding_id": v.finding_id, "reason": v.reason}
            for v in verdicts
            if v.verdict == REFUTED
        ],
        "needs_human": [
            {"finding_id": v.finding_id, "reason": v.reason}
            for v in verdicts
            if v.verdict == UNCLEAR
        ],
    }


def render_report(verdicts: Sequence[Verdict]) -> str:
    """Markdown summary: corrections first, then unresolved, then confirmed."""
    summary = aggregate(verdicts)
    lines = ["# Verification report", ""]
    lines.append(
        f"{summary['total']} findings checked — "
        f"{summary['counts'][CONFIRMED]} confirmed · "
        f"{summary['counts'][REFUTED]} refuted · "
        f"{summary['counts'][UNCLEAR]} unclear"
    )
    if summary["corrections"]:
        lines += ["", "## Refuted — apply corrections"]
        for c in summary["corrections"]:
            lines.append(f"- **{c['finding_id']}** — {c['reason'] or 'no reason given'}")
    if summary["needs_human"]:
        lines += ["", "## Unclear — needs a human"]
        for c in summary["needs_human"]:
            lines.append(f"- **{c['finding_id']}** — {c['reason'] or 'no reason given'}")
    confirmed = [v for v in verdicts if v.verdict == CONFIRMED]
    if confirmed:
        lines += ["", "## Confirmed"]
        for v in confirmed:
            lines.append(f"- {v.finding_id}")
    return "\n".join(lines) + "\n"
