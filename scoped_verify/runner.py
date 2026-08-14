"""Retry-safe execution of briefs against any callable model.

The runner is model-agnostic: you pass ``call(prompt) -> response_text``
(an Anthropic/OpenAI SDK call, a subprocess, anything). What the runner
guarantees is the retry contract from the measured incident:

- a retry re-sends the SAME small brief — cost stays O(brief), never
  O(whole audit);
- a finding that stays unparseable/errored after ``max_attempts`` is
  reported as ``unclear`` and skipped — the synthesizer handles it. It is
  never silently dropped and never fabricated into a pass.
"""
from __future__ import annotations

from typing import Callable, List, Optional, Sequence

from .models import UNCLEAR, Brief, Verdict
from .verdicts import parse_verdict

CallFn = Callable[[str], str]
RetryHook = Callable[[str, int, str], None]


def run_brief(brief: Brief, call: CallFn, max_attempts: int = 2,
              on_retry: Optional[RetryHook] = None) -> Verdict:
    prompt = brief.render_markdown()
    last_note = ""
    for attempt in range(1, max_attempts + 1):
        try:
            response = call(prompt)
        except Exception as exc:  # model/transport error → retry same brief
            last_note = f"call error: {exc}"
            if on_retry and attempt < max_attempts:
                on_retry(brief.id, attempt, last_note)
            continue
        verdict = parse_verdict(brief.id, response, attempts=attempt)
        if verdict.verdict != UNCLEAR or verdict.reason != "unparseable response":
            return verdict
        last_note = "unparseable response"
        if on_retry and attempt < max_attempts:
            on_retry(brief.id, attempt, last_note)
    return Verdict(
        finding_id=brief.id,
        verdict=UNCLEAR,
        reason=f"skipped after {max_attempts} attempts ({last_note})",
        attempts=max_attempts,
    )


def run_briefs(briefs: Sequence[Brief], call: CallFn, max_attempts: int = 2,
               on_retry: Optional[RetryHook] = None) -> List[Verdict]:
    return [run_brief(b, call, max_attempts=max_attempts, on_retry=on_retry)
            for b in briefs]
