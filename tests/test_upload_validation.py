import json
import unittest
from io import BytesIO

import pandas as pd

from src.dashboard_utils import (
    read_uploaded_dataset,
    read_uploaded_schema,
    validate_uploaded_dataset,
    calculate_quality_metrics,
    export_quality_report,
)


class UploadValidationTests(unittest.TestCase):

    def setUp(self):

        self.df = pd.DataFrame({
            "record_id": ["LF001", "LF002"],
            "text": [
                "My payment failed.",
                "Where is my package?",
            ],
            "intent": [
                "billing",
                "shipping",
            ],
            "sentiment": [
                "negative",
                "neutral",
            ],
            "urgency": [
                "high",
                "medium",
            ],
            "review_required": [
                "human_review",
                "no_review",
            ],
        })

        self.csv_content = self.df.to_csv(
            index=False
        ).encode("utf-8")

    def test_csv_upload(self):

        result = read_uploaded_dataset(
            "dataset.csv",
            self.csv_content,
        )

        self.assertEqual(len(result), 2)
        self.assertEqual(len(result.columns), 6)

        self.assertEqual(
            result.iloc[0]["record_id"],
            "LF001",
        )

    def test_excel_upload(self):

        buffer = BytesIO()

        self.df.to_excel(
            buffer,
            index=False,
            engine="openpyxl",
        )

        result = read_uploaded_dataset(
            "dataset.xlsx",
            buffer.getvalue(),
        )

        self.assertEqual(len(result), 2)

        self.assertEqual(
            result.iloc[1]["intent"],
            "shipping",
        )

    def test_unsupported_file_rejected(self):

        with self.assertRaises(ValueError):

            read_uploaded_dataset(
                "dataset.pdf",
                b"Invalid document",
            )

    def test_empty_file_rejected(self):

        with self.assertRaises(ValueError):

            read_uploaded_dataset(
                "dataset.csv",
                b"",
            )

    def test_duplicate_columns_rejected(self):

        content = (
            b"record_id,text,intent,intent\n"
            b"LF001,Hello,billing,billing\n"
        )

        with self.assertRaises(ValueError):

            read_uploaded_dataset(
                "duplicate.csv",
                content,
            )

    def test_valid_dataset_passes(self):

        report = validate_uploaded_dataset(
            self.df
        )

        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["error_count"], 0)
        self.assertEqual(report["row_count"], 2)

    def test_invalid_label_detected(self):

        invalid_df = self.df.copy()

        invalid_df.loc[0, "intent"] = (
            "unknown_category"
        )

        report = validate_uploaded_dataset(
            invalid_df
        )

        self.assertEqual(report["status"], "FAIL")

        self.assertIn(
            "intent",
            report["invalid_label_details"],
        )

        metrics = calculate_quality_metrics(
            invalid_df
        )

        self.assertEqual(metrics["invalid_labels"], 1)
        self.assertEqual(metrics["validity_rate"], 87.5)

    def test_missing_label_detected(self):

        incomplete_df = self.df.copy()

        incomplete_df.loc[0, "sentiment"] = ""

        report = validate_uploaded_dataset(
            incomplete_df
        )

        metrics = calculate_quality_metrics(
            incomplete_df
        )

        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(metrics["missing_labels"], 1)

        self.assertEqual(
            metrics["completeness_rate"],
            87.5,
        )

    def test_custom_schema_upload(self):

        schema_content = json.dumps({
            "accuracy": [
                "correct",
                "incorrect",
            ],
            "clarity": [
                "good",
                "poor",
            ],
        }).encode("utf-8")

        schema = read_uploaded_schema(
            schema_content
        )

        custom_df = pd.DataFrame({
            "record_id": ["LLM001"],
            "text": ["What is 2 + 2? Answer: 4."],
            "accuracy": ["correct"],
            "clarity": ["good"],
        })

        report = validate_uploaded_dataset(
            custom_df,
            schema,
        )

        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["annotation_fields"], 2)

    def test_json_report_export(self):

        report = validate_uploaded_dataset(
            self.df
        )

        exported = export_quality_report(report)

        self.assertIsInstance(exported, bytes)

        restored = json.loads(
            exported.decode("utf-8")
        )

        self.assertEqual(restored["status"], "PASS")
        self.assertEqual(restored["row_count"], 2)
        self.assertEqual(restored, report)


if __name__ == "__main__":
    unittest.main()