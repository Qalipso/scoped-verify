import unittest

from scoped_verify import (
    CONFIRMED,
    REFUTED,
    UNCLEAR,
    UNPARSEABLE,
    aggregate,
    parse_verdict,
    render_report,
)


class TestParseVerdict(unittest.TestCase):
    def test_canonical_format(self):
        v = parse_verdict("A-1", "VERDICT: refuted\nREASON: the observer IS instantiated in app.py:12")
        self.assertEqual(v.verdict, REFUTED)
        self.assertIn("app.py:12", v.reason)

    def test_case_and_markdown_tolerant(self):
        v = parse_verdict("A-1", "**Verdict:** Confirmed\n**Reason:** matches the source")
        self.assertEqual(v.verdict, CONFIRMED)

    def test_markdown_bold_before_colon(self):
        v = parse_verdict("A-1", "**VERDICT**: confirmed\n**REASON**: matches the code")
        self.assertEqual(v.verdict, CONFIRMED)
        self.assertEqual(v.reason, "matches the code")

    def test_template_echo_is_not_an_answer(self):
        # A model that repeats the brief's format line before answering must
        # be parsed by its actual answer, not the echoed template.
        v = parse_verdict(
            "A-1",
            "Reply format is VERDICT: confirmed | refuted | unclear.\n"
            "VERDICT: refuted\nREASON: the claim is wrong",
        )
        self.assertEqual(v.verdict, REFUTED)

    def test_template_echo_alone_is_unparseable(self):
        v = parse_verdict("A-1", "VERDICT: confirmed | refuted | unclear\nREASON: <one or two sentences>")
        self.assertEqual(v.verdict, UNCLEAR)
        self.assertEqual(v.reason, UNPARSEABLE)

    def test_last_verdict_wins_over_deliberation(self):
        v = parse_verdict(
            "A-1",
            "At first glance VERDICT: confirmed seemed right.\n"
            "But line 12 disproves it.\nVERDICT: refuted\nREASON: see line 12",
        )
        self.assertEqual(v.verdict, REFUTED)
        self.assertEqual(v.reason, "see line 12")

    def test_reason_before_verdict_is_ignored(self):
        v = parse_verdict(
            "A-1",
            "The reason: I checked the file.\nVERDICT: confirmed\nREASON: line 42 matches",
        )
        self.assertEqual(v.reason, "line 42 matches")

    def test_multiline_reason_captured(self):
        v = parse_verdict(
            "A-1",
            "VERDICT: refuted\nREASON: first line of reason.\nSecond line with the key detail.",
        )
        self.assertIn("key detail", v.reason)

    def test_json_response(self):
        v = parse_verdict("A-1", '{"verdict": "confirmed", "reason": "checked"}')
        self.assertEqual(v.verdict, CONFIRMED)
        self.assertEqual(v.reason, "checked")

    def test_yes_no_fallback(self):
        self.assertEqual(parse_verdict("A-1", "Yes, this is correct.").verdict, CONFIRMED)
        self.assertEqual(parse_verdict("A-1", "No — line 237 shows otherwise").verdict, REFUTED)

    def test_garbage_is_unclear_never_a_pass(self):
        v = parse_verdict("A-1", "As an AI language model I think many things")
        self.assertEqual(v.verdict, UNCLEAR)
        self.assertEqual(v.reason, "unparseable response")

    def test_empty_is_unclear(self):
        self.assertEqual(parse_verdict("A-1", "").verdict, UNCLEAR)


class TestAggregate(unittest.TestCase):
    def setUp(self):
        self.verdicts = [
            parse_verdict("A-1", "VERDICT: confirmed"),
            parse_verdict("A-2", "VERDICT: refuted\nREASON: wrong line"),
            parse_verdict("A-3", "gibberish"),
        ]

    def test_counts(self):
        summary = aggregate(self.verdicts)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["counts"][CONFIRMED], 1)
        self.assertEqual(summary["counts"][REFUTED], 1)
        self.assertEqual(summary["counts"][UNCLEAR], 1)

    def test_corrections_carry_reasons(self):
        summary = aggregate(self.verdicts)
        self.assertEqual(summary["corrections"], [{"finding_id": "A-2", "reason": "wrong line"}])

    def test_report_orders_corrections_first(self):
        report = render_report(self.verdicts)
        self.assertLess(report.index("Refuted"), report.index("Unclear"))
        self.assertLess(report.index("Unclear"), report.index("Confirmed"))
        self.assertIn("A-2", report)


if __name__ == "__main__":
    unittest.main()
