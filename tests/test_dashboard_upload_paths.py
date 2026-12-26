"""Exercise real page rendering with in-memory uploads."""
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
CSV = (b"record_id,text,intent,sentiment,urgency,review_required\n"
       b"LF001,Receipt please,billing,neutral,low,no_review\n"
       b"LF002,Parcel late,shipping,negative,medium,human_review\n")
CUSTOM = "Upload Custom JSON"


def upload(data, name="sample.csv"):
    stream = BytesIO(data)
    stream.name = name
    return stream


class DashboardUploadTests(unittest.TestCase):
    def render(self, files=None, schema=None, agreement=False):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertFalse(app.exception)
        page = "Reviewer Agreement" if agreement else "Upload & Validation"

        def supply(*args, **kwargs):
            return (files or {}).get(kwargs.get("key"))

        with patch("streamlit.file_uploader", side_effect=supply):
            app.radio[0].set_value(page).run()
            if agreement:
                app.radio(key="agreement_mode").set_value("Upload Reviewer Files").run()
            if schema:
                label = "Annotation schema" if agreement else "Select validation schema"
                next(s for s in app.selectbox if s.label == label).select(schema).run()
        self.assertFalse(app.exception)
        return app

    def message(self, elements, fragment):
        self.assertIn(fragment, "\n".join(e.value for e in elements))

    def test_wait_for_dataset(self):
        self.message(self.render().info, "Upload a dataset")

    def test_valid_csv(self):
        app = self.render({"dataset_upload": upload(CSV)})
        self.assertFalse(app.error)
        self.message(app.success, "VALIDATION PASSED")
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Label Validity"], "100.0%")
        self.assertEqual(metrics["Completeness"], "100.0%")

    def test_bad_intent(self):
        app = self.render({"dataset_upload": upload(CSV.replace(b"billing", b"unknown"))})
        self.message(app.error, "VALIDATION FAILED")

    def test_incomplete_columns(self):
        app = self.render({"dataset_upload": upload(b"record_id,text\nLF001,Hello\n")})
        self.message(app.warning, "Some structural checks")

    def test_broken_workbook(self):
        app = self.render({"dataset_upload": upload(b"broken", "broken.xlsx")})
        self.message(app.error, "Unable to process dataset")

    def test_llm_schema(self):
        app = self.render(schema="LLM Response Evaluation")
        self.message(app.success, "Schema loaded: 6 fields")

    def test_wait_for_custom_schema(self):
        self.message(self.render(schema=CUSTOM).info, "Upload a valid JSON schema")

    def test_bad_schema(self):
        app = self.render({"custom_json_schema": upload(b"{", "bad.json")}, CUSTOM)
        self.message(app.error, "Invalid JSON schema file")

    def test_incomplete_reviewer_set(self):
        app = self.render({"agreement_source": upload(CSV)}, agreement=True)
        self.message(app.info, "Upload all three files")

    def test_bad_reviewer_schema(self):
        app = self.render({"agreement_json": upload(b"{", "bad.json")}, CUSTOM, True)
        self.message(app.error, "Invalid JSON schema file")

    def compare(self, source):
        return self.render({
            "agreement_source": source,
            "agreement_reviewer_a": upload(CSV, "a.csv"),
            "agreement_reviewer_b": upload(CSV.replace(b"neutral", b"positive"), "b.csv"),
        }, agreement=True)

    def test_source_missing_text(self):
        self.message(self.compare(upload(b"record_id\nLF001\n")).error,
                     "Source dataset requires")

    def test_corrupt_source(self):
        self.message(self.compare(upload(b"broken", "source.xlsx")).error,
                     "Unable to complete comparison")

    def test_one_difference_in_eight_labels(self):
        app = self.compare(upload(b"record_id,text\nLF001,Receipt please\nLF002,Parcel late\n"))
        self.assertFalse(app.error)
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Overall Agreement"], "87.50%")
        self.assertEqual(metrics["Matching Labels"], "7")
