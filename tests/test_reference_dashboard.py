import json
import unittest
import zipfile

from io import BytesIO
from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.reference_utils import (
    run_reference_demo,
    build_reference_matrix,
)


class ReferenceDashboardTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.completed = run_reference_demo()

        cls.simulated = run_reference_demo(
            simulate_errors=True
        )

        cls.incomplete = run_reference_demo(
            incomplete_demo=True
        )

    def test_completed_dataset_status(self):

        summary = self.completed["summary"]

        self.assertEqual(
            summary["status"],
            "COMPLETE",
        )

        self.assertEqual(
            summary["reference_records"],
            60,
        )

        self.assertEqual(
            summary["validation_issues"],
            0,
        )

    def test_completed_label_agreement(self):

        summary = self.completed["summary"]

        self.assertEqual(
            summary["compared_labels"],
            240,
        )

        self.assertEqual(
            summary["matching_labels"],
            134,
        )

        self.assertEqual(
            summary["mismatched_labels"],
            106,
        )

        self.assertAlmostEqual(
            summary["agreement_rate"],
            55.83,
            places=2,
        )

    def test_exact_record_matching(self):

        summary = self.completed["summary"]

        self.assertEqual(
            summary["exact_matching_records"],
            16,
        )

        self.assertAlmostEqual(
            summary["exact_record_rate"],
            26.67,
            places=2,
        )

    def test_simulated_error_detection(self):

        summary = self.simulated["summary"]

        self.assertEqual(
            summary["matching_labels"],
            228,
        )

        self.assertEqual(
            summary["mismatched_labels"],
            12,
        )

        self.assertEqual(
            summary["agreement_rate"],
            95.0,
        )

        self.assertEqual(
            len(self.simulated["disagreements"]),
            12,
        )

    def test_simulated_record_agreement(self):

        summary = self.simulated["summary"]

        self.assertEqual(
            summary["exact_matching_records"],
            48,
        )

        self.assertEqual(
            summary["exact_record_rate"],
            80.0,
        )

        self.assertEqual(
            summary["coverage_rate"],
            100.0,
        )

    def test_incomplete_dataset_detection(self):

        summary = self.incomplete["summary"]

        self.assertEqual(
            summary["status"],
            "INCOMPLETE",
        )

        self.assertEqual(
            summary["validation_issues"],
            240,
        )

        self.assertEqual(
            summary["coverage_rate"],
            0.0,
        )

        self.assertIsNone(
            summary["agreement_rate"]
        )

        self.assertIsNone(
            summary["mean_field_kappa"]
        )

    def test_reference_confusion_matrix(self):

        matrix = build_reference_matrix(
            self.simulated["confusion"],
            "intent",
        )

        self.assertEqual(
            matrix.shape,
            (5, 5),
        )

        self.assertEqual(
            int(matrix.to_numpy().sum()),
            60,
        )

        matched = sum(
            int(matrix.loc[label, label])
            for label in matrix.index
        )

        self.assertEqual(matched, 57)

    def test_invalid_reference_field(self):

        with self.assertRaises(ValueError):

            build_reference_matrix(
                self.completed["confusion"],
                "invalid_field",
            )

    def test_reference_export_archive(self):

        archive = self.simulated["archive"]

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
                "reference_summary.json",
            }

            self.assertEqual(
                set(file.namelist()),
                expected_files,
            )

            summary = json.loads(
                file.read("reference_summary.json")
            )

            self.assertEqual(
                summary["mismatched_labels"],
                12,
            )

    def test_reference_dashboard_modes(self):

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
            "Reference Evaluation"
        ).run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        scenarios = [
            ("Completed Annotations", "55.83%"),
            ("Simulated Errors", "95.00%"),
            ("Incomplete Annotations", "N/A"),
        ]

        for mode, expected in scenarios:

            with self.subTest(mode=mode):

                selector = next(
                    item
                    for item in app.selectbox
                    if item.label == "Select evaluation mode"
                )

                selector.select(mode).run()

                self.assertFalse(app.exception)

                if mode == "Incomplete Annotations":
                    self.assertTrue(app.error)
                    self.assertTrue(
                        any(
                            "240 validation issues" in item.value
                            for item in app.error
                        )
                    )
                else:
                    self.assertFalse(app.error)

                self.assertEqual(
                    app.metric[1].value,
                    expected,
                )


if __name__ == "__main__":
    unittest.main()