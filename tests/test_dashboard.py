import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class DashboardTests(unittest.TestCase):

    def setUp(self):
        app_path = (
            Path(__file__).resolve().parents[1]
            / "app.py"
        )

        self.app = AppTest.from_file(
            str(app_path),
            default_timeout=30,
        )

        self.app.run()

    def test_dashboard_loads(self):
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)

    def test_dashboard_metrics(self):
        self.assertEqual(len(self.app.metric), 4)
        self.assertEqual(self.app.metric[0].value, "60")
        self.assertEqual(self.app.metric[1].value, "4")

    def test_dataset_explorer(self):
        self.app.radio[0].set_value(
            "Dataset Explorer"
        ).run()

        self.assertFalse(self.app.exception)
        self.assertEqual(
            self.app.title[0].value,
            "Dataset Explorer",
        )

    def test_schema_manager(self):
        self.app.radio[0].set_value(
            "Schema Manager"
        ).run()

        self.assertFalse(self.app.exception)
        self.assertEqual(
            self.app.title[0].value,
            "Schema Manager",
        )

    def test_custom_schema_display(self):
        self.app.radio[0].set_value(
            "Schema Manager"
        ).run()

        selector = next(
            item for item in self.app.selectbox
            if item.label == "Select schema"
        )

        selector.select(
            "LLM Response Evaluation"
        ).run()

        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.metric[0].value, "6")
        self.assertEqual(self.app.metric[1].value, "21")

    def test_dataset_switching(self):
        self.app.selectbox[0].select(
            "Adjudicated Dataset"
        ).run()

        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)
        self.assertEqual(self.app.metric[0].value, "60")



    def select_expanded_dataset(self, name):
        selector = next(
            item for item in self.app.selectbox
            if item.label == "Active dataset"
        )

        selector.select(name).run()

        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)

        return {
            metric.label: str(metric.value).replace(",", "")
            for metric in self.app.metric
        }

    def test_expanded_reference_dataset(self):
        metrics = self.select_expanded_dataset(
            "Expanded Reference Dataset"
        )

        self.assertEqual(metrics["Total Records"], "1000")
        self.assertEqual(metrics["Annotation Fields"], "4")
        self.assertEqual(metrics["Label Validity"], "100.0%")
        self.assertEqual(metrics["Human Review"], "306")

    def test_expanded_adjudicated_dataset(self):
        metrics = self.select_expanded_dataset(
            "Expanded Adjudicated Dataset"
        )

        self.assertEqual(metrics["Total Records"], "1000")
        self.assertEqual(metrics["Annotation Fields"], "4")
        self.assertEqual(metrics["Label Validity"], "100.0%")

    def test_expanded_reviewer_a(self):
        metrics = self.select_expanded_dataset(
            "Expanded Reviewer A"
        )

        self.assertEqual(metrics["Total Records"], "1000")
        self.assertEqual(metrics["Annotation Fields"], "4")

    def test_expanded_reviewer_b(self):
        metrics = self.select_expanded_dataset(
            "Expanded Reviewer B"
        )

        self.assertEqual(metrics["Total Records"], "1000")
        self.assertEqual(metrics["Annotation Fields"], "4")

    def test_expanded_dataset_explorer(self):
        self.select_expanded_dataset(
            "Expanded Reference Dataset"
        )

        self.app.radio[0].set_value(
            "Dataset Explorer"
        ).run()

        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)

        self.assertEqual(
            self.app.title[0].value,
            "Dataset Explorer",
        )

        selector = next(
            item for item in self.app.selectbox
            if item.label == "Active dataset"
        )

        self.assertEqual(
            selector.value,
            "Expanded Reference Dataset",
        )

    def test_return_to_original_dataset(self):
        self.select_expanded_dataset(
            "Expanded Reference Dataset"
        )

        metrics = self.select_expanded_dataset(
            "Reference Dataset"
        )

        self.assertEqual(metrics["Total Records"], "60")
        self.assertEqual(metrics["Human Review"], "25")


if __name__ == "__main__":
    unittest.main()