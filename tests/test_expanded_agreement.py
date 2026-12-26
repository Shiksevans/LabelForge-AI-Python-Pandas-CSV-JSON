import io
import json
import unittest
import zipfile
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.agreement_utils import (
    run_agreement_analysis,
    build_confusion_matrix,
)
from src.schema_config import DEFAULT_ALLOWED


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "expanded"


class ExpandedAgreementTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        def load(filename):
            return pd.read_csv(
                DATA / filename,
                dtype=str,
                keep_default_na=False,
                encoding="utf-8-sig",
            )

        cls.source = load("unlabeled_source.csv")
        cls.reviewer_a = load("reviewer_a.csv")
        cls.reviewer_b = load("reviewer_b.csv")

        cls.result = run_agreement_analysis(
            cls.source,
            cls.reviewer_a,
            cls.reviewer_b,
            schema=DEFAULT_ALLOWED,
        )

        cls.summary = cls.result["summary"]

    def test_expanded_dataset_sizes(self):

        self.assertEqual(len(self.source), 1000)
        self.assertEqual(len(self.reviewer_a), 1000)
        self.assertEqual(len(self.reviewer_b), 1000)

    def test_expanded_comparison_complete(self):

        self.assertEqual(
            self.summary["status"],
            "COMPLETE",
        )

        self.assertEqual(
            self.summary["validation_issues"],
            0,
        )

        self.assertEqual(
            self.summary["total_fields"],
            4,
        )

    def test_expanded_agreement_rate(self):

        self.assertEqual(
            self.summary["total_pairs"],
            4000,
        )

        self.assertEqual(
            self.summary["matching_labels"],
            3700,
        )

        self.assertAlmostEqual(
            self.summary["agreement_rate"],
            92.5,
            places=2,
        )

    def test_expanded_mean_kappa(self):

        self.assertAlmostEqual(
            self.summary["mean_field_kappa"],
            0.8790,
            places=4,
        )

        self.assertEqual(
            self.summary["defined_kappa_fields"],
            4,
        )

    def test_expanded_disagreement_count(self):

        disagreements = self.result["disagreements"]

        self.assertEqual(len(disagreements), 300)

        self.assertEqual(
            self.summary["disagreements"],
            300,
        )

        self.assertTrue(
            (
                disagreements["annotator_a_label"]
                != disagreements["annotator_b_label"]
            ).all()
        )

    def test_expanded_disagreements_by_field(self):

        counts = (
            self.result["disagreements"]["field"]
            .value_counts()
            .to_dict()
        )

        expected = {
            "intent": 75,
            "sentiment": 75,
            "urgency": 75,
            "review_required": 75,
        }

        self.assertEqual(counts, expected)

    def test_expanded_confusion_matrices(self):

        for field in DEFAULT_ALLOWED:

            with self.subTest(field=field):

                matrix = build_confusion_matrix(
                    self.result["confusion"],
                    field,
                )

                self.assertEqual(
                    int(matrix.to_numpy().sum()),
                    1000,
                )

                matches = sum(
                    int(matrix.loc[label, label])
                    for label in matrix.index
                    if label in matrix.columns
                )

                self.assertEqual(matches, 925)

    def test_expanded_archive(self):

        archive_data = self.result["archive"]

        with zipfile.ZipFile(
            io.BytesIO(archive_data)
        ) as archive:

            self.assertIsNone(archive.testzip())

            expected_files = {
                "field_agreement.csv",
                "confusion_matrices.csv",
                "disagreements.csv",
                "validation_issues.csv",
                "validation_report.json",
                "agreement_report.md",
                "agreement_summary.json",
            }

            self.assertTrue(
                expected_files.issubset(
                    set(archive.namelist())
                )
            )

            summary = json.loads(
                archive.read(
                    "agreement_summary.json"
                )
            )

            self.assertEqual(
                summary["total_records"],
                1000,
            )

            self.assertEqual(
                summary["matching_labels"],
                3700,
            )

            exported = pd.read_csv(
                io.BytesIO(
                    archive.read("disagreements.csv")
                ),
                dtype=str,
                keep_default_na=False,
            )

            self.assertEqual(len(exported), 300)

    def load_agreement_dashboard(self):

        app = AppTest.from_file(
            str(ROOT / "app.py"),
            default_timeout=60,
        )

        app.run()

        app.radio[0].set_value(
            "Reviewer Agreement"
        ).run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        return app

    def test_expanded_dashboard_metrics(self):

        app = self.load_agreement_dashboard()

        app.radio(
            key="agreement_mode"
        ).set_value(
            "Expanded Demonstration"
        ).run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        metrics = {}

        for item in app.metric:
            metrics.setdefault(
                item.label,
                str(item.value).replace(",", ""),
            )

        expected = {
            "Source Records": "1000",
            "Overall Agreement": "92.50%",
            "Mean Field Kappa": "0.8790",
            "Disagreements": "300",
            "Annotation Fields": "4",
            "Paired Labels": "4000",
            "Matching Labels": "3700",
            "Validation Issues": "0",
        }

        for label, value in expected.items():

            with self.subTest(metric=label):
                self.assertEqual(
                    metrics[label],
                    value,
                )

    def test_agreement_dataset_switching(self):

        app = self.load_agreement_dashboard()

        for mode, records, agreement in [
            ("Expanded Demonstration", "1000", "92.50%"),
            ("Demonstration", "60", "97.50%"),
            ("Expanded Demonstration", "1000", "92.50%"),
        ]:

            with self.subTest(mode=mode):

                app.radio(
                    key="agreement_mode"
                ).set_value(mode).run()

                self.assertFalse(app.exception)
                self.assertFalse(app.error)

                metrics = {
                    item.label: str(item.value).replace(",", "")
                    for item in app.metric
                }

                self.assertEqual(
                    metrics["Source Records"],
                    records,
                )

                self.assertEqual(
                    metrics["Overall Agreement"],
                    agreement,
                )


if __name__ == "__main__":
    unittest.main()