"""Automated tests for the LabelForge AI Export Center."""

import json
import unittest
import zipfile

from io import BytesIO
from pathlib import Path

import pandas as pd

from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from src.export_utils import (
    DATASETS,
    load_export_dataset,
    dataframe_to_csv,
    dataframe_to_excel,
    dictionary_to_json,
    generate_quality_export,
    generate_demo_reports,
    generate_project_workbook,
    generate_project_archive,
)


class ExportCenterTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.reports = generate_demo_reports()

        cls.dataset = load_export_dataset(
            "Reference Dataset"
        )

    # 01 - Available datasets

    def test_available_datasets(self):

        self.assertEqual(len(DATASETS), 5)

        for name in DATASETS:

            with self.subTest(dataset=name):

                dataset = load_export_dataset(name)

                self.assertFalse(dataset.empty)
                self.assertEqual(len(dataset), 60)
                self.assertIn("record_id", dataset.columns)
                self.assertIn("text", dataset.columns)

    # 02 - Invalid dataset selection

    def test_unknown_dataset_rejected(self):

        with self.assertRaises(ValueError):

            load_export_dataset(
                "Nonexistent Dataset"
            )

    # 03 - CSV export integrity

    def test_csv_export(self):

        exported = dataframe_to_csv(self.dataset)

        self.assertIsInstance(exported, bytes)

        restored = pd.read_csv(
            BytesIO(exported),
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )

        pd.testing.assert_frame_equal(
            restored,
            self.dataset,
        )

    # 04 - Individual Excel export

    def test_excel_export(self):

        exported = dataframe_to_excel(
            self.dataset
        )

        self.assertIsInstance(exported, bytes)

        workbook = load_workbook(
            BytesIO(exported)
        )

        self.addCleanup(workbook.close)

        self.assertIn(
            "Dataset",
            workbook.sheetnames,
        )

        worksheet = workbook["Dataset"]

        self.assertEqual(worksheet.max_row, 61)
        self.assertEqual(worksheet.max_column, 6)

        self.assertEqual(
            worksheet["A1"].value,
            "record_id",
        )

        self.assertEqual(
            worksheet["A2"].value,
            "LF001",
        )

    # 05 - Excel formatting

    def test_excel_formatting(self):

        exported = dataframe_to_excel(
            self.dataset
        )

        workbook = load_workbook(
            BytesIO(exported)
        )

        self.addCleanup(workbook.close)

        worksheet = workbook.active

        self.assertTrue(
            worksheet["A1"].font.bold
        )

        self.assertEqual(
            worksheet.freeze_panes,
            "A2",
        )

        self.assertIsNotNone(
            worksheet.auto_filter.ref
        )

        self.assertFalse(
            worksheet.sheet_view.showGridLines
        )

    # 06 - JSON export

    def test_json_export(self):

        data = {
            "application": "LabelForge AI",
            "records": 60,
            "status": "PASS",
        }

        exported = dictionary_to_json(data)

        self.assertIsInstance(exported, bytes)

        restored = json.loads(
            exported.decode("utf-8")
        )

        self.assertEqual(restored, data)

    # 07 - Quality report

    def test_quality_report(self):

        report = generate_quality_export(
            self.dataset
        )

        metrics = report["quality_metrics"]

        self.assertEqual(
            report["validation"]["status"],
            "PASS",
        )

        self.assertEqual(
            metrics["total_records"],
            60,
        )

        self.assertEqual(
            metrics["valid_labels"],
            240,
        )

        self.assertEqual(
            metrics["validity_rate"],
            100.0,
        )

        self.assertEqual(
            metrics["completeness_rate"],
            100.0,
        )

    # 08 - Complete Excel workbook

    def test_complete_workbook(self):

        exported = generate_project_workbook(
            self.reports
        )

        workbook = load_workbook(
            BytesIO(exported)
        )

        self.addCleanup(workbook.close)

        expected_sheets = [
            "Executive Summary",
            "Reference Dataset",
            "Adjudicated Dataset",
            "Reviewer A",
            "Reviewer B",
            "Reviewer Agreement",
            "Reviewer Disagreements",
            "Agreement Matrix",
            "Reference Evaluation",
            "Reference Mismatches",
            "Reference Matrix",
        ]

        self.assertEqual(
            workbook.sheetnames,
            expected_sheets,
        )

        summary = workbook["Executive Summary"]

        self.assertEqual(
            summary["B2"].value,
            "LabelForge AI",
        )

        self.assertEqual(
            workbook["Reference Dataset"].max_row,
            61,
        )

        self.assertEqual(
            workbook["Reference Mismatches"].max_row,
            107,
        )

    # 09 - Consolidated ZIP archive

    def test_complete_zip_archive(self):

        exported = generate_project_archive(
            self.reports
        )

        self.assertIsInstance(exported, bytes)

        with zipfile.ZipFile(
            BytesIO(exported)
        ) as archive:

            self.assertIsNone(archive.testzip())

            self.assertEqual(
                len(archive.namelist()),
                10,
            )

            self.assertIn(
                "LabelForge_AI_Report.xlsx",
                archive.namelist(),
            )

            self.assertIn(
                "reports/quality_report.json",
                archive.namelist(),
            )

            self.assertIn(
                "README.txt",
                archive.namelist(),
            )

            quality = json.loads(
                archive.read(
                    "reports/quality_report.json"
                )
            )

            self.assertEqual(
                quality["validation"]["status"],
                "PASS",
            )

            for filename in [
                "reports/reviewer_agreement.zip",
                "reports/reference_evaluation.zip",
            ]:

                with zipfile.ZipFile(
                    BytesIO(archive.read(filename))
                ) as nested:

                    self.assertIsNone(
                        nested.testzip()
                    )

    # 10 - Export Center interface

    def test_export_dashboard(self):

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
            "Export Center"
        ).run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        self.assertEqual(
            app.metric[0].value,
            "5",
        )

        self.assertEqual(
            app.metric[1].value,
            "97.50%",
        )

        self.assertEqual(
            app.metric[2].value,
            "55.83%",
        )

        self.assertEqual(
            app.metric[3].value,
            "100.00%",
        )

        categories = [
            "Complete Reports",
            "Individual Datasets",
            "Evaluation Reports",
            "Active Workspace",
        ]

        for category in categories:

            with self.subTest(category=category):

                selector = next(
                    item for item in app.radio
                    if item.label == "Export category"
                )

                selector.set_value(category).run()

                self.assertFalse(app.exception)
                self.assertFalse(app.error)


if __name__ == "__main__":
    unittest.main()