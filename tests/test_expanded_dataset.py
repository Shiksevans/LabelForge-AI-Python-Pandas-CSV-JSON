import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import generate_expanded_dataset as gen


class ExpandedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = gen.build()
        cls.rows = {name: list(csv.DictReader(io.StringIO(data.decode())))
                    for name, data in cls.files.items() if name.endswith(".csv")}
        cls.ref = cls.rows["reference_dataset.csv"]

    def test_ids(self):
        self.assertEqual([r["record_id"] for r in self.ref], [f"LFX{i:04}" for i in range(1, 1001)])

    def test_messages(self):
        self.assertEqual(len({" ".join(r["text"].lower().split()) for r in self.ref}), 1000)

    def test_counts(self):
        self.assertEqual(gen.Counter(r["intent"] for r in self.ref),
                         dict(billing=240, technical_support=220, shipping=190,
                              account_access=200, product_feedback=150))

    def test_routing(self):
        self.assertTrue(all(r["review_required"] == "human_review" for r in self.ref if r["urgency"] == "high"))
        self.assertTrue(any(r["urgency"] == "medium" and r["review_required"] == "human_review" for r in self.ref))

    def test_alignment(self):
        for name in ("reference_dataset", "reviewer_a", "reviewer_b", "adjudicated_dataset"):
            self.assertEqual([{k:r[k] for k in ("record_id","text")} for r in self.rows[name+".csv"]],
                             self.rows["unlabeled_source.csv"])

    def test_agreement(self):
        diff = [(a["record_id"], f, a[f], b[f]) for a,b in zip(self.rows["reviewer_a.csv"],
                self.rows["reviewer_b.csv"]) for f in gen.FIELDS if a[f] != b[f]]
        self.assertEqual(len(diff), 300)
        self.assertCountEqual(diff, [(r["record_id"], r["field"], r["annotator_a_label"],
                              r["annotator_b_label"]) for r in self.rows["adjudication_log.csv"]])
        self.assertEqual(json.loads(self.files["dataset_summary.json"])["agreement_percent"], 92.5)

    def test_final(self):
        self.assertEqual(self.ref, self.rows["adjudicated_dataset.csv"])

    def test_repeatable(self):
        self.assertEqual(self.files, gen.build())

    def test_protected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviewer_a.csv"
            path.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                gen.write_files(Path(tmp))
            self.assertEqual(path.read_bytes(), b"existing")

    def test_bundled_data(self):
        for name, data in self.files.items():
            self.assertEqual((gen.OUTPUT / name).read_bytes().replace(b"\r\n", b"\n"), data)
