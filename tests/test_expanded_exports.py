import unittest
import json
import zipfile
from io import BytesIO
from pathlib import Path
import pandas as pd
from openpyxl import load_workbook
from src.export_utils import (
    DATASETS, EXPANDED, load_export_dataset, generate_demo_reports,
    generate_project_archive, generate_project_workbook, dictionary_to_json,
)


class ExpandedExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = generate_demo_reports(expanded=True)
        cls.book = generate_project_workbook(cls.r)
        cls.archive = generate_project_archive(cls.r, workbook=cls.book)

    def test_catalog(self):
        self.assertEqual(len(DATASETS), 5)
        self.assertEqual(len(EXPANDED), 6)
        for name in EXPANDED:
            df = load_export_dataset(name, expanded=True)
            self.assertEqual(len(df), 300 if name == "Simulated Decision Log" else 1000)
            self.assertEqual(json.loads(dictionary_to_json(df.to_dict("records"))), df.to_dict("records"))

    def test_agreement(self):
        s = self.r["agreement"]["summary"]
        self.assertEqual(s["total_pairs"], 4000)
        self.assertEqual(s["disagreements"], 300)
        self.assertEqual(s["agreement_rate"], 92.5)

    def test_reference(self):
        s = self.r["evaluation"]["summary"]
        self.assertEqual(s["matching_labels"], 4000)
        self.assertEqual(s["mismatched_labels"], 0)

    def test_workbook(self):
        wb = load_workbook(BytesIO(self.book), read_only=True)
        try:
            self.assertEqual(len(wb.sheetnames), 13)
            for sheet in ("Reference Dataset", "Adjudicated Dataset", "Reviewer A",
                          "Reviewer B", "Unlabeled Source"):
                self.assertEqual(wb[sheet].max_row, 1001)
            self.assertEqual(wb["Simulated Decisions"].max_row, 301)
        finally:
            wb.close()

    def test_archive(self):
        with zipfile.ZipFile(BytesIO(self.archive)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()), 13)
            self.assertEqual(z.read("LabelForge_AI_Report.xlsx"), self.book)
            for name in ("reviewer_agreement", "reference_evaluation"):
                with zipfile.ZipFile(BytesIO(z.read(f"reports/{name}.zip"))) as nested:
                    self.assertIsNone(nested.testzip())

    def test_decisions(self):
        with zipfile.ZipFile(BytesIO(self.archive)) as z:
            log = pd.read_csv(BytesIO(z.read("reports/adjudication_log.csv")), dtype=str)
            self.assertEqual(len(log), 300)
            self.assertTrue(log.adjudication_status.eq("resolved").all())
            self.assertTrue(log.adjudication_rationale.notna().all())

    def test_summary(self):
        with zipfile.ZipFile(BytesIO(self.archive)) as z:
            summary = json.loads(z.read("reports/executive_summary.json"))
            self.assertEqual(summary["Reviewer Agreement (%)"], 92.5)
            self.assertEqual(summary["Reference Records"], 1000)
            quality = json.loads(z.read("reports/quality_report.json"))
            self.assertEqual(quality["quality_metrics"]["valid_labels"], 4000)

    def test_interface(self):
        from streamlit.testing.v1 import AppTest
        path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(path), default_timeout=90).run()
        app.radio[0].set_value("Export Center").run()
        app.selectbox(key="export_collection").select("Expanded (1,000 records)").run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(app.metric[1].value, "92.50%")
        app.radio(key="export_category").set_value("Individual Datasets").run()
        app.selectbox(key="expanded_individual_export_dataset").select("Simulated Decision Log").run()
        self.assertFalse(app.exception)
        self.assertEqual(next(x.value for x in app.metric if x.label == "Records"), "300")
        app.radio(key="export_category").set_value("Evaluation Reports").run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        app.selectbox(key="export_collection").select("Original (60 records)").run()
        self.assertEqual(app.metric[1].value, "97.50%")
