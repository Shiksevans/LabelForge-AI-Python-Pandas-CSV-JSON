import io
import json
import unittest
import zipfile
from pathlib import Path

from src.expanded_reference import BLANK, MODES, SIM, evaluate_expanded


class ExpandedReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {mode: evaluate_expanded(mode) for mode in MODES}

    def test_reviewers(self):
        for suffix, count in [("A", 152), ("B", 148)]:
            with self.subTest(reviewer=suffix):
                s = self.results["Expanded Reviewer " + suffix]["summary"]
                self.assertEqual(s["mismatched_labels"], count)
                self.assertEqual(s["exact_matching_records"], 1000 - count)
                self.assertAlmostEqual(s["agreement_rate"], 100 - count / 40)

    def test_complete(self):
        for name, result in self.results.items():
            if name != BLANK:
                with self.subTest(mode=name):
                    s = result["summary"]
                    self.assertEqual(s["status"], "COMPLETE")
                    self.assertEqual(s["compared_labels"], 4000)
                    self.assertEqual(s["validation_issues"], 0)
                    self.assertEqual(int(result["confusion"]["count"].astype(int).sum()), 4000)

    def test_adjudicated(self):
        s = self.results["Expanded Adjudicated Dataset"]["summary"]
        self.assertEqual(s["matching_labels"], 4000)
        self.assertEqual(s["exact_matching_records"], 1000)
        self.assertEqual(s["mean_field_kappa"], 1)

    def test_simulation(self):
        r = self.results[SIM]
        self.assertEqual(r["summary"]["agreement_rate"], 95)
        self.assertEqual(r["summary"]["exact_record_rate"], 80)
        self.assertEqual(r["disagreements"]["record_id"].nunique(), 200)
        self.assertEqual(sorted(r["disagreements"]["field"].value_counts()), [50]*4)

    def test_incomplete(self):
        s = self.results[BLANK]["summary"]
        self.assertEqual(s["status"], "INCOMPLETE")
        self.assertEqual(s["validation_issues"], 4000)
        self.assertEqual(s["compared_labels"], 0)
        self.assertIsNone(s["agreement_rate"])
        self.assertIsNone(s["mean_field_kappa"])

    def test_archives(self):
        for name, r in self.results.items():
            with zipfile.ZipFile(io.BytesIO(r["archive"])) as z:
                self.assertIsNone(z.testzip())
                summary = json.loads(z.read("reference_summary.json"))
                self.assertIn(name, summary["scenario"])
                self.assertEqual(summary["reference_records"], 1000)
                self.assertEqual(summary["matching_labels"], r["summary"]["matching_labels"])

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            evaluate_expanded("invalid")

    def test_dashboard_switching(self):
        from streamlit.testing.v1 import AppTest
        path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(path), default_timeout=60).run()
        app.radio[0].set_value("Reference Evaluation").run()
        for name, expected in [
            ("Expanded Reviewer A", "96.20%"),
            ("Expanded Reviewer B", "96.30%"),
            ("Expanded Adjudicated Dataset", "100.00%"),
            (SIM, "95.00%"), (BLANK, "N/A"),
            ("Completed Annotations", "55.83%"),
        ]:
            with self.subTest(mode=name):
                app.selectbox(key="reference_mode").select(name).run()
                self.assertFalse(app.exception)
                if name == BLANK:
                    self.assertEqual([x.value for x in app.error],
                                     ["4000 validation issues detected."])
                else:
                    self.assertFalse(app.error)
                self.assertEqual(app.metric[1].value, expected)
                self.assertEqual(str(app.metric[0].value).replace(",", ""),
                                 "1000" if name in MODES else "60")
