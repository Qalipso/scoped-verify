import unittest

from scoped_verify import CONFIRMED, UNCLEAR, Finding, build_brief, run_brief, run_briefs


def make_brief(fid="A-1"):
    return build_brief(Finding(id=fid, claim="observer never instantiated"))


class TestRunBrief(unittest.TestCase):
    def test_success_first_attempt(self):
        v = run_brief(make_brief(), lambda p: "VERDICT: confirmed\nREASON: checked")
        self.assertEqual(v.verdict, CONFIRMED)
        self.assertEqual(v.attempts, 1)

    def test_retry_resends_identical_prompt(self):
        # The entire point of the pattern: a retry costs O(brief), and the
        # brief does not grow or mutate between attempts.
        prompts = []

        def flaky(prompt):
            prompts.append(prompt)
            if len(prompts) == 1:
                raise TimeoutError("stall")
            return "VERDICT: refuted\nREASON: wrong line"

        v = run_brief(make_brief(), flaky, max_attempts=3)
        self.assertEqual(v.verdict, "refuted")
        self.assertEqual(v.attempts, 2)
        self.assertEqual(len(set(prompts)), 1)

    def test_exhausted_attempts_become_unclear_not_a_pass(self):
        def always_fails(prompt):
            raise TimeoutError("stall")

        v = run_brief(make_brief(), always_fails, max_attempts=2)
        self.assertEqual(v.verdict, UNCLEAR)
        self.assertIn("skipped after 2 attempts", v.reason)

    def test_unparseable_is_retried_then_skipped(self):
        calls = []

        def gibberish(prompt):
            calls.append(prompt)
            return "hmm, interesting question"

        v = run_brief(make_brief(), gibberish, max_attempts=2)
        self.assertEqual(v.verdict, UNCLEAR)
        self.assertEqual(len(calls), 2)

    def test_on_retry_hook_fires(self):
        events = []

        def flaky(prompt):
            if not events:
                raise RuntimeError("boom")
            return "VERDICT: confirmed"

        run_brief(
            make_brief(), flaky, max_attempts=2,
            on_retry=lambda fid, attempt, note: events.append((fid, attempt, note)),
        )
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0][0], "A-1")
        self.assertIn("boom", events[0][2])

    def test_run_briefs_keeps_order(self):
        briefs = [make_brief("A-1"), make_brief("A-2")]
        verdicts = run_briefs(briefs, lambda p: "VERDICT: confirmed")
        self.assertEqual([v.finding_id for v in verdicts], ["A-1", "A-2"])


if __name__ == "__main__":
    unittest.main()
