import csv
import tempfile
import unittest
from pathlib import Path

from src.compare_to_reference import compare_to_reference


class ReferenceSchemaTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.schema = Path("examples/custom_schema.json")

        self.annotations = self.root / "annotations.csv"
        self.reference = self.root / "reference.csv"
        self.output = self.root / "reports"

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
                "Q: Capital of Kenya? A: Mombasa.",
                "incorrect",
                "highly_relevant",
                "good",
                "safe",
                "fully_compliant",
                "poor",
            ],
            [
                "LLM003",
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
            self.annotations,
            self.columns,
            self.records,
        )

        self.write_csv(
            self.reference,
            self.columns,
            self.records,
        )

    def write_csv(self, path, columns, rows):
        with path.open(
            "w", encoding="utf-8", newline=""
        ) as file:
            writer = csv.writer(file)
            writer.writerow(columns)
            writer.writerows(rows)

    def run_reference(self):
        return compare_to_reference(
            self.annotations,
            self.reference,
            self.output,
            schema=self.schema,
        )

    def read_report(self, filename):
        with (self.output / filename).open(
            encoding="utf-8-sig", newline=""
        ) as file:
            return list(csv.DictReader(file))

    def test_custom_reference_complete(self):
        report = self.run_reference()

        self.assertEqual(report["status"], "COMPLETE")
        self.assertEqual(report["issues_count"], 0)
        self.assertEqual(report["reference_row_count"], 3)

    def test_all_reference_rows_match(self):
        report = self.run_reference()

        self.assertEqual(
            report["exact_match_on_all_fields_rows"],
            3,
        )

    def test_six_custom_fields_reported(self):
        self.run_reference()

        metrics = self.read_report("field_agreement.csv")

        self.assertEqual(len(metrics), 6)

        self.assertEqual(
            {row["field"] for row in metrics},
            set(self.columns[2:]),
        )

    def test_reference_disagreement_detected(self):
        modified = [row.copy() for row in self.records]

        modified[0][2] = "incorrect"

        self.write_csv(
            self.annotations,
            self.columns,
            modified,
        )

        report = self.run_reference()

        self.assertEqual(
            report["exact_match_on_all_fields_rows"],
            2,
        )

        disagreements = self.read_report(
            "disagreements.csv"
        )

        self.assertEqual(len(disagreements), 1)
        self.assertEqual(
            disagreements[0]["field"],
            "accuracy",
        )

    def test_invalid_custom_annotation(self):
        modified = [row.copy() for row in self.records]

        modified[0][2] = "invalid_accuracy"

        self.write_csv(
            self.annotations,
            self.columns,
            modified,
        )

        report = self.run_reference()

        self.assertGreater(report["issues_count"], 0)

    def test_missing_schema_column_rejected(self):
        columns = self.columns[:-1]
        rows = [row[:-1] for row in self.records]

        self.write_csv(
            self.annotations,
            columns,
            rows,
        )

        with self.assertRaises(ValueError):
            self.run_reference()


if __name__ == "__main__":
    unittest.main()