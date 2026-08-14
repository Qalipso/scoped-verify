import json
import pathlib
import tempfile
import unittest

from scoped_verify.cli import main

FINDINGS = [
    {
        "id": "AUDIT-042",
        "claim": "UserPaymentObserver is never instantiated",
        "evidence": ["line 237: created but never used"],
        "source_refs": ["context.py:237"],
    },
    {
        "id": "AUDIT-043",
        "claim": "retry loop has no backoff",
        "evidence": ["while True: fetch() with no sleep"],
        "source_refs": ["worker.py:88"],
    },
]


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        self.findings_path = self.dir / "findings.json"
        self.findings_path.write_text(json.dumps(FINDINGS), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_check_clean(self):
        self.assertEqual(main(["check", str(self.findings_path)]), 0)

    def test_check_flags_file_dump(self):
        bad = FINDINGS + [
            {"id": "AUDIT-044", "claim": "x", "evidence": ["z" * 10_000]}
        ]
        path = self.dir / "bad.json"
        path.write_text(json.dumps(bad), encoding="utf-8")
        self.assertEqual(main(["check", str(path)]), 1)

    def test_briefs_writes_files_and_manifest(self):
        out = self.dir / "briefs"
        self.assertEqual(
            main(["briefs", str(self.findings_path), "-o", str(out)]), 0
        )
        self.assertTrue((out / "AUDIT-042.md").exists())
        self.assertTrue((out / "AUDIT-043.json").exists())
        man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(man["briefs"]), 2)

    def test_aggregate_end_to_end(self):
        vdir = self.dir / "verdicts"
        vdir.mkdir()
        (vdir / "AUDIT-042.txt").write_text(
            "VERDICT: refuted\nREASON: instantiated in app.py:12", encoding="utf-8"
        )
        (vdir / "AUDIT-043.txt").write_text("VERDICT: confirmed", encoding="utf-8")
        report_path = self.dir / "report.md"
        self.assertEqual(
            main(["aggregate", str(vdir), "-o", str(report_path)]), 0
        )
        report = report_path.read_text(encoding="utf-8")
        self.assertIn("1 confirmed", report)
        self.assertIn("1 refuted", report)
        self.assertIn("app.py:12", report)

    def test_findings_wrapper_object_accepted(self):
        path = self.dir / "wrapped.json"
        path.write_text(json.dumps({"findings": FINDINGS}), encoding="utf-8")
        self.assertEqual(main(["check", str(path)]), 0)


if __name__ == "__main__":
    unittest.main()
