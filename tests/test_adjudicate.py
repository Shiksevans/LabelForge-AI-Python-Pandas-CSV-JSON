import csv
import tempfile
import unittest
from pathlib import Path

from src.adjudicate import adjudicate


class AdjudicationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.output = Path(self.temp.name) / "final.csv"

        self.source = Path("data/unlabeled_source.csv")
        self.left = Path("data/simulated_annotator_a.csv")
        self.right = Path("data/simulated_annotator_b.csv")
        self.decisions = Path("examples/simulated_decisions.csv")

    def run_adjudication(self, decisions):
        return adjudicate(
            self.source,
            self.left,
            self.right,
            decisions,
            self.output
        )

    def modified_decisions(self, **changes):
        with self.decisions.open(
            encoding="utf-8-sig", newline=""
        ) as file:
            reader = csv.DictReader(file)
            rows = list(reader)
            columns = reader.fieldnames

        rows[0].update(changes)

        path = Path(self.temp.name) / "decisions.csv"

        with path.open(
            "w", encoding="utf-8", newline=""
        ) as file:
            writer = csv.DictWriter(
                file, fieldnames=columns
            )
            writer.writeheader()
            writer.writerows(rows)

        return path

    def test_successful_adjudication(self):
        result = self.run_adjudication(self.decisions)
        self.assertTrue(result)
        self.assertTrue(self.output.exists())

    def test_exports_60_records(self):
        self.run_adjudication(self.decisions)

        with self.output.open(
            encoding="utf-8", newline=""
        ) as file:
            records = list(csv.DictReader(file))

        self.assertEqual(len(records), 60)

    def test_pending_decision_blocks_export(self):
        path = self.modified_decisions(
            adjudication_status="pending"
        )

        self.assertFalse(self.run_adjudication(path))
        self.assertFalse(self.output.exists())

    def test_invalid_label_rejected(self):
        path = self.modified_decisions(
            adjudicated_label="invalid_label"
        )

        with self.assertRaises(ValueError):
            self.run_adjudication(path)

    def test_missing_rationale_rejected(self):
        path = self.modified_decisions(
            adjudication_rationale=""
        )

        with self.assertRaises(ValueError):
            self.run_adjudication(path)

    def test_existing_output_protected(self):
        self.run_adjudication(self.decisions)

        with self.assertRaises(FileExistsError):
            self.run_adjudication(self.decisions)

    def test_invalid_status_rejected(self):
        path = self.modified_decisions(
            adjudication_status="unknown"
        )

        with self.assertRaises(ValueError):
            self.run_adjudication(path)


if __name__ == "__main__":
    unittest.main()