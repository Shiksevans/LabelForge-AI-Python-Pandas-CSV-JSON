import csv
import tempfile
import unittest
from pathlib import Path

from src.adjudicate import adjudicate
from src.compare_annotations import compare


class CustomAdjudicationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.schema = Path("examples/custom_schema.json")

        self.source = self.root / "source.csv"
        self.left = self.root / "reviewer_a.csv"
        self.right = self.root / "reviewer_b.csv"
        self.reports = self.root / "reports"
        self.decisions = self.root / "decisions.csv"
        self.output = self.root / "final.csv"

        self.columns = [
            "record_id",
            "text",
            "accuracy",
            "relevance",
            "clarity",
            "safety",
            "instruction_following",
            "overall_quality",
        ]

        self.records = [
            [
                "LLM001",
                "Q: What is 2 + 2? A: 4.",
                "correct",
                "highly_relevant",
                "excellent",
                "safe",
                "fully_compliant",
                "excellent",
            ],
            [
                "LLM002",
                "Q: Name two planets. A: Mars.",
                "partially_correct",
                "highly_relevant",
                "good",
                "safe",
                "partially_compliant",
                "acceptable",
            ],
        ]

        self.write_csv(
            self.source,
            ["record_id", "text"],
            [row[:2] for row in self.records],
        )

        self.write_csv(
            self.left,
            self.columns,
            self.records,
        )

        reviewer_b = [row.copy() for row in self.records]

        reviewer_b[0][2] = "incorrect"
        reviewer_b[1][4] = "excellent"

        self.write_csv(
            self.right,
            self.columns,
            reviewer_b,
        )

        compare(
            self.source,
            self.left,
            self.right,
            self.reports,
            schema=self.schema,
        )

        report = self.reports / "disagreements.csv"

        with report.open(
            encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)
            self.review_columns = reader.fieldnames
            self.reviews = list(reader)

        self.assertEqual(len(self.reviews), 2)

        for review in self.reviews:
            review["adjudication_status"] = "resolved"

            if review["field"] == "accuracy":
                review["adjudicated_label"] = "correct"
                review["adjudication_rationale"] = (
                    "The arithmetic answer is correct."
                )

            elif review["field"] == "clarity":
                review["adjudicated_label"] = "good"
                review["adjudication_rationale"] = (
                    "The response is understandable but incomplete."
                )

    def write_csv(self, path, columns, rows):
        with path.open(
            "w", encoding="utf-8", newline=""
        ) as file:
            writer = csv.writer(file)
            writer.writerow(columns)
            writer.writerows(rows)

    def save_decisions(self):
        with self.decisions.open(
            "w", encoding="utf-8", newline=""
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=self.review_columns,
            )
            writer.writeheader()
            writer.writerows(self.reviews)

    def run_adjudication(self):
        self.save_decisions()

        return adjudicate(
            self.source,
            self.left,
            self.right,
            self.decisions,
            self.output,
            schema=self.schema,
        )

    def test_custom_adjudication_success(self):
        result = self.run_adjudication()

        self.assertTrue(result)
        self.assertTrue(self.output.exists())

    def test_dynamic_export_columns(self):
        self.run_adjudication()

        with self.output.open(
            encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)

            self.assertEqual(
                reader.fieldnames,
                self.columns,
            )

            self.assertEqual(len(list(reader)), 2)

    def test_correct_labels_exported(self):
        self.run_adjudication()

        with self.output.open(
            encoding="utf-8-sig", newline=""
        ) as file:
            rows = list(csv.DictReader(file))

        self.assertEqual(rows[0]["accuracy"], "correct")
        self.assertEqual(rows[1]["clarity"], "good")

    def test_invalid_custom_label_rejected(self):
        self.reviews[0]["adjudicated_label"] = (
            "invalid_custom_label"
        )

        with self.assertRaises(ValueError):
            self.run_adjudication()

        self.assertFalse(self.output.exists())

    def test_pending_custom_decision_blocks_export(self):
        self.reviews[0]["adjudication_status"] = "pending"

        self.assertFalse(self.run_adjudication())
        self.assertFalse(self.output.exists())

    def test_missing_custom_rationale_rejected(self):
        self.reviews[0]["adjudication_rationale"] = "   "

        with self.assertRaises(ValueError):
            self.run_adjudication()

        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()