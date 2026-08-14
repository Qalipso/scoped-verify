import unittest

from scoped_verify import (
    BriefBudgetError,
    BudgetPolicy,
    Finding,
    FindingError,
    build_brief,
    build_briefs,
    check_finding,
    estimate_tokens,
    manifest,
)
from scoped_verify.briefs import TRUNCATION_MARKER


def make_finding(**overrides):
    data = dict(
        id="AUDIT-042",
        claim="UserPaymentObserver is never instantiated",
        evidence=["line 237: created but never used"],
        source_refs=["context.py:237"],
    )
    data.update(overrides)
    return Finding(**data)


class TestFindingValidation(unittest.TestCase):
    def test_requires_id(self):
        with self.assertRaises(FindingError):
            Finding(id="", claim="something")

    def test_requires_claim(self):
        with self.assertRaises(FindingError):
            Finding(id="A-1", claim="   ")

    def test_from_dict_roundtrip(self):
        f = make_finding()
        self.assertEqual(Finding.from_dict(f.to_dict()), f)


class TestBriefRendering(unittest.TestCase):
    def test_render_contains_all_sections(self):
        brief = build_brief(make_finding(context="payments module"))
        text = brief.render_markdown()
        for expected in (
            "AUDIT-042",
            "UserPaymentObserver",
            "line 237",
            "context.py:237",
            "payments module",
            "VERDICT: confirmed | refuted | unclear",
        ):
            self.assertIn(expected, text)

    def test_brief_is_small(self):
        brief = build_brief(make_finding())
        self.assertLess(estimate_tokens(brief.render_markdown()), 500)


class TestBudgetEnforcement(unittest.TestCase):
    def test_oversized_evidence_truncated_by_default(self):
        finding = make_finding(evidence=["x" * 5_000])
        brief = build_brief(finding)
        self.assertTrue(brief.truncated)
        self.assertIn(TRUNCATION_MARKER, brief.render_markdown())
        self.assertLess(len(brief.finding.evidence[0]), 5_000)

    def test_raw_file_dump_rejected_in_strict_mode(self):
        finding = make_finding(evidence=["x" * 10_000])
        with self.assertRaises(BriefBudgetError):
            build_brief(finding, policy=BudgetPolicy(strict=True))

    def test_raw_file_dump_gets_the_specific_diagnosis(self):
        # A 10k-char item must be diagnosed as a pasted file (with the
        # remediation hint), not as a generic over-cap truncation warning.
        finding = make_finding(evidence=["x" * 10_000])
        violations = check_finding(finding)
        self.assertEqual(len(violations), 1)
        self.assertIn("pasted file", violations[0])
        self.assertIn("path:line", violations[0])

    def test_multiline_source_ref_flagged(self):
        finding = make_finding(source_refs=["def foo():\n    pass"])
        violations = check_finding(finding)
        self.assertTrue(any("source_refs" in v for v in violations))

    def test_clean_finding_has_no_violations(self):
        self.assertEqual(check_finding(make_finding()), [])

    def test_brief_over_budget_after_truncation_raises(self):
        # 30 evidence items at the per-item cap exceed a tiny brief budget.
        finding = make_finding(evidence=["y" * 1_500] * 30)
        policy = BudgetPolicy(max_brief_tokens=1_000)
        with self.assertRaises(BriefBudgetError):
            build_brief(finding, policy=policy)


class TestManifest(unittest.TestCase):
    def test_manifest_counts_tokens(self):
        briefs = build_briefs([make_finding(), make_finding(id="AUDIT-043")])
        man = manifest(briefs)
        self.assertEqual(len(man["briefs"]), 2)
        self.assertGreater(man["total_est_tokens"], 0)
        self.assertEqual(
            man["total_est_tokens"],
            sum(e["est_tokens"] for e in man["briefs"]),
        )


if __name__ == "__main__":
    unittest.main()
