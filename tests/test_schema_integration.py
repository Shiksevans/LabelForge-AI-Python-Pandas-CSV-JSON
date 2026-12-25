import csv
import tempfile
import unittest
from pathlib import Path

from src.compare_annotations import compare
from src.schema_config import load_schema


class SchemaIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.schema = Path("examples/custom_schema.json")

        self.source = self.root / "source.csv"
        self.left = self.root / "reviewer_a.csv"
        self.right = self.root / "reviewer_b.csv"
        self.output = self.root / "reports"

        self.fields = [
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
                "Q: What is the capital of Kenya? A: Mombasa.",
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
            self.source,
            ["record_id", "text"],
            [row[:2] for row in self.records],
        )

        self.write_csv(
            self.left,
            self.fields,
            self.records,
        )

        self.write_csv(
            self.right,
            self.fields,
            self.records,
        )

    def write_csv(self, path, columns, rows):
        with path.open(
            "w", encoding="utf-8", newline=""
        ) as file:
            writer = csv.writer(file)
            writer.writerow(columns)
            writer.writerows(rows)

    def run_comparison(self):
        return compare(
            self.source,
            self.left,
            self.right,
            self.output,
            schema=self.schema,
        )

    def read_report(self, filename):
        with (self.output / filename).open(
            encoding="utf-8-sig", newline=""
        ) as file:
            return list(csv.DictReader(file))

    def test_custom_schema_loads(self):
        schema = load_schema(self.schema)

        self.assertEqual(len(schema), 6)
        self.assertEqual(
            sum(len(values) for values in schema.values()),
            21,
        )

    def test_custom_comparison_complete(self):
        report = self.run_comparison()

        self.assertEqual(report["status"], "COMPLETE")
        self.assertEqual(report["source_row_count"], 3)
        self.assertEqual(report["issues_count"], 0)

    def test_six_fields_reported(self):
        self.run_comparison()

        metrics = self.read_report("field_agreement.csv")

        self.assertEqual(len(metrics), 6)
        self.assertEqual(
            {row["field"] for row in metrics},
            set(self.fields[2:]),
        )

    def test_perfect_agreement(self):
        self.run_comparison()

        metrics = self.read_report("field_agreement.csv")

        for row in metrics:
            self.assertEqual(int(row["matching_n"]), 3)
            self.assertEqual(
                float(row["percent_agreement"]),
                100.0,
            )

    def test_detects_custom_disagreement(self):
        modified = [row.copy() for row in self.records]

        modified[0][4] = "good"

        self.write_csv(
            self.right,
            self.fields,
            modified,
        )

        self.run_comparison()

        disagreements = self.read_report(
            "disagreements.csv"
        )

        self.assertEqual(len(disagreements), 1)
        self.assertEqual(
            disagreements[0]["field"], "clarity"
        )
        self.assertEqual(
            disagreements[0]["record_id"], "LLM001"
        )

    def test_invalid_custom_label_detected(self):
        modified = [row.copy() for row in self.records]

        modified[0][2] = "unknown_accuracy"

        self.write_csv(
            self.right,
            self.fields,
            modified,
        )

        report = self.run_comparison()

        self.assertGreater(report["issues_count"], 0)

        issues = self.read_report("validation_issues.csv")

        self.assertTrue(
            any(
                row["issue"] == "invalid_label"
                for row in issues
            )
        )


if __name__ == "__main__":
    unittest.main()