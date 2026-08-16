"""Command-line interface.

    scoped-verify check findings.json          # lint findings against the budget (CI gate)
    scoped-verify briefs findings.json -o out/ # write one brief per finding + manifest
    scoped-verify aggregate verdicts/ -o report.md
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import List

from .briefs import BriefBudgetError, BudgetPolicy, build_briefs, check_finding, manifest
from .models import DEFAULT_QUESTION, Finding, FindingError
from .verdicts import parse_verdict, render_report

_UNSAFE_FILENAME_CHARS = re.compile(r'[/\\:*?"<>|\s]+')


def _slug(finding_id: str) -> str:
    """Filename-safe form of a finding id (the id itself stays untouched)."""
    return _UNSAFE_FILENAME_CHARS.sub("_", finding_id).strip("_") or "finding"


def _load_findings(path: pathlib.Path) -> List[Finding]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "findings" in data:
        data = data["findings"]
    if not isinstance(data, list):
        raise SystemExit(
            f"error: {path} must contain a JSON array of findings "
            f"(or an object with a 'findings' array)"
        )
    findings = [Finding.from_dict(item) for item in data]
    seen: dict = {}
    for f in findings:
        key = _slug(f.id)
        if key in seen:
            raise SystemExit(
                f"error: duplicate finding id {f.id!r}"
                + (f" (collides with {seen[key]!r} as a filename)" if seen[key] != f.id else "")
                + " — ids must be unique or briefs would overwrite each other"
            )
        seen[key] = f.id
    return findings


def cmd_check(args: argparse.Namespace) -> int:
    findings = _load_findings(pathlib.Path(args.findings))
    policy = BudgetPolicy()  # strict has no effect on check_finding
    violations: List[str] = []
    for finding in findings:
        violations.extend(check_finding(finding, policy))
    if violations:
        for v in violations:
            print(f"VIOLATION  {v}")
        print(f"\n{len(violations)} violation(s) in {len(findings)} finding(s).")
        return 1
    print(f"OK  {len(findings)} finding(s) within the narrow-scope budget.")
    return 0


def cmd_briefs(args: argparse.Namespace) -> int:
    findings = _load_findings(pathlib.Path(args.findings))
    policy = BudgetPolicy(strict=args.strict)
    briefs = build_briefs(findings, question=args.question, policy=policy)
    out = pathlib.Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    for brief in briefs:
        stem = _slug(brief.id)
        (out / f"{stem}.md").write_text(brief.render_markdown(), encoding="utf-8")
        (out / f"{stem}.json").write_text(
            json.dumps(brief.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
        )
    man = manifest(briefs)
    (out / "manifest.json").write_text(
        json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    truncated = sum(1 for b in briefs if b.truncated)
    print(
        f"Wrote {len(briefs)} brief(s) to {out}/ "
        f"(≈{man['total_est_tokens']} tokens total, {truncated} truncated)."
    )
    return 0


def cmd_aggregate(args: argparse.Namespace) -> int:
    src = pathlib.Path(args.verdicts)
    files = sorted(
        p for p in src.iterdir() if p.suffix in (".txt", ".json", ".md") and p.is_file()
        and p.name != "manifest.json"
    )
    if not files:
        raise SystemExit(f"error: no verdict files (*.txt, *.json, *.md) in {src}")
    by_stem: dict = {}
    for p in files:
        if p.stem in by_stem:
            raise SystemExit(
                f"error: multiple verdict files for {p.stem!r} "
                f"({by_stem[p.stem].name} and {p.name}) — keep exactly one per finding"
            )
        by_stem[p.stem] = p
    verdicts = [
        parse_verdict(stem, p.read_text(encoding="utf-8"))
        for stem, p in by_stem.items()
    ]
    report = render_report(verdicts)
    if args.output:
        pathlib.Path(args.output).write_text(report, encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        print(report, end="")
    return 0


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scoped-verify",
        description="Narrow-scope verification briefs for AI-agent fan-out.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="lint findings against the narrow-scope budget")
    p_check.add_argument("findings", help="findings JSON file")
    p_check.set_defaults(func=cmd_check)

    p_briefs = sub.add_parser("briefs", help="generate one brief per finding")
    p_briefs.add_argument("findings", help="findings JSON file")
    p_briefs.add_argument("-o", "--output", default="briefs", help="output directory")
    p_briefs.add_argument("--question", default=DEFAULT_QUESTION)
    p_briefs.add_argument(
        "--strict", action="store_true",
        help="reject budget violations instead of truncating",
    )
    p_briefs.set_defaults(func=cmd_briefs)

    p_agg = sub.add_parser("aggregate", help="aggregate verdict files into a report")
    p_agg.add_argument("verdicts", help="directory of verdict files (one per finding)")
    p_agg.add_argument("-o", "--output", default="", help="report path (default: stdout)")
    p_agg.set_defaults(func=cmd_aggregate)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, json.JSONDecodeError, FindingError, BriefBudgetError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
