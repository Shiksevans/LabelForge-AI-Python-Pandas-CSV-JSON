import json
import unittest
import zipfile

from io import BytesIO
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.agreement_utils import (
    run_demo_analysis,
    build_confusion_matrix,
    load_demo_datasets,
)


class AgreementDashboardTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.result = run_demo_analysis()
        cls.summary = cls.result["summary"]

    def test_demo_datasets_load(self):

        source, reviewer_a, reviewer_b = (
            load_demo_datasets()
        )

        self.assertEqual(len(source), 60)
        self.assertEqual(len(reviewer_a), 60)
        self.assertEqual(len(reviewer_b), 60)

    def test_comparison_complete(self):

        self.assertEqual(
            self.summary["status"],
            "COMPLETE",
        )

        self.assertEqual(
            self.summary["validation_issues"],
            0,
        )

    def test_overall_agreement(self):

        self.assertEqual(
            self.summary["total_pairs"],
            240,
        )

        self.assertEqual(
            self.summary["matching_labels"],
            234,
        )

        self.assertAlmostEqual(
            self.summary["agreement_rate"],
            97.50,
            places=2,
        )

    def test_mean_field_kappa(self):

        self.assertAlmostEqual(
            self.summary["mean_field_kappa"],
            0.9052,
            places=4,
        )

        self.assertEqual(
            self.summary["defined_kappa_fields"],
            4,
        )

    def test_disagreement_count(self):

        disagreements = self.result["disagreements"]

        self.assertEqual(len(disagreements), 6)

        self.assertEqual(
            self.summary["disagreements"],
            6,
        )

        self.assertTrue(
            disagreements["adjudication_status"]
            .eq("pending")
            .all()
        )

    def test_intent_confusion_matrix(self):

        matrix = build_confusion_matrix(
            self.result["confusion"],
            "intent",
        )

        self.assertEqual(matrix.shape, (5, 5))

        self.assertEqual(
            int(matrix.to_numpy().sum()),
            60,
        )

        self.assertEqual(
            matrix.loc[
                "product_feedback",
                "technical_support"
            ],
            1,
        )

    def test_sentiment_confusion_matrix(self):

        matrix = build_confusion_matrix(
            self.result["confusion"],
            "sentiment",
        )

        self.assertEqual(matrix.shape, (4, 4))

        self.assertEqual(
            matrix.loc["mixed", "positive"],
            1,
        )

        self.assertEqual(
            matrix.loc["neutral", "neutral"],
            39,
        )

    def test_unknown_field_rejected(self):

        with self.assertRaises(ValueError):

            build_confusion_matrix(
                self.result["confusion"],
                "unknown_field",
            )

    def test_downloadable_archive(self):

        archive = self.result["archive"]

        self.assertIsInstance(archive, bytes)

        with zipfile.ZipFile(BytesIO(archive)) as file:

            self.assertIsNone(file.testzip())

            expected_files = {
                "field_agreement.csv",
                "confusion_matrices.csv",
                "disagreements.csv",
                "validation_issues.csv",
                "validation_report.json",
                "agreement_report.md",
                "agreement_summary.json",
            }

            self.assertEqual(
                set(file.namelist()),
                expected_files,
            )

            summary = json.loads(
                file.read("agreement_summary.json")
            )

            self.assertEqual(
                summary["matching_labels"],
                234,
            )

    def test_agreement_dashboard_loads(self):

        app_path = (
            Path(__file__).resolve().parents[1]
            / "app.py"
        )

        app = AppTest.from_file(
            str(app_path),
            default_timeout=30,
        )

        app.run()

        app.radio[0].set_value(
            "Reviewer Agreement"
        ).run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        self.assertEqual(
            app.metric[0].value,
            "60",
        )

        self.assertEqual(
            app.metric[1].value,
            "97.50%",
        )

        self.assertEqual(
            app.metric[2].value,
            "0.9052",
        )


if __name__ == "__main__":
    unittest.main()