import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from checker import check


ROOT = Path(__file__).parent


class CheckerTests(unittest.TestCase):
    def test_original_examples(self):
        cases = json.loads((ROOT / "examples/cases.json").read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["name"]):
                result = check(case["reference"], case["answer"])
                self.assertEqual([c["verdict"] for c in result["claims"]], case["expected"])
                self.assertEqual(sum(result["summary"].values()), len(case["expected"]))
                for claim in result["claims"]:
                    if claim["evidence"]:
                        self.assertIn(claim["evidence"], case["reference"])

    def test_changed_facts_are_never_supported(self):
        reference = "Customers may return unopened items within 30 days of delivery."
        for answer in (
            "Customers may return unopened items within 60 days of delivery.",
            "Customers may not return unopened items within 30 days of delivery.",
            "Customers may return unopened items.",
            "Customers may return unopened items within 30 days of delivery and shipping is free.",
        ):
            with self.subTest(answer=answer):
                self.assertEqual(check(reference, answer)["claims"][0]["verdict"], "uncertain")

    def test_order_and_multiplicity_matter(self):
        for reference, answer in (("Alice paid Bob.", "Bob paid Alice."),
                                  ("Fees apply once.", "Fees apply once once.")):
            self.assertNotEqual(check(reference, answer)["claims"][0]["verdict"], "supported")

    def test_typography_and_contractions(self):
        result = check("Refunds cannot be reversed.", "REFUNDS can’t be reversed!")
        self.assertEqual(result["claims"][0]["verdict"], "supported")

    def test_questions_are_not_support(self):
        for reference, answer in (("Shipping is free?", "Shipping is free."),
                                  ("Shipping is free.", "Shipping is free?")):
            self.assertNotEqual(check(reference, answer)["claims"][0]["verdict"], "supported")

    def test_empty_inputs(self):
        for reference, answer in (("", "Hello"), ("Hello", "  "),
                                  ("!!!", "Hello"), ("Hello", "...")):
            with self.subTest(reference=reference, answer=answer):
                with self.assertRaises(ValueError):
                    check(reference, answer)

    def test_cli_runs_from_another_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, str(ROOT / "checker.py"), "--demo"],
                                    cwd=directory, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)), 3)

    def test_cli_file_inputs_and_error(self):
        result = subprocess.run([sys.executable, str(ROOT / "checker.py"),
                                 "--reference", str(ROOT / "examples/policy.txt"),
                                 "--answer", str(ROOT / "examples/answer.txt")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["summary"],
                         {"supported": 1, "uncertain": 1, "unsupported": 1})
        result = subprocess.run([sys.executable, str(ROOT / "checker.py"),
                                 "--reference", str(ROOT / "missing.txt"),
                                 "--answer", str(ROOT / "examples/answer.txt")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("error:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
