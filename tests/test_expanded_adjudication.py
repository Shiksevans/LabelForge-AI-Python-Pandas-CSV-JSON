import unittest
from pathlib import Path
import pandas as pd

from src.expanded_adjudication import DATA, NAME, create_expanded_workspace, queue_page
from src.adjudication_utils import (
    calculate_progress, filter_decisions, generate_final_dataset,
    save_decision, reopen_decision,
)
from src.session_utils import create_session_backup, restore_session_backup


class ExpandedAdjudicationTests(unittest.TestCase):
    def setUp(self):
        self.ws = create_expanded_workspace()
        self.rows = self.ws["decisions"]

    def resolve(self, row):
        save_decision(self.ws, row.record_id, row.field, row.annotator_a_label,
                      "Using reviewer A for this workflow test.")

    def test_initial(self):
        self.assertEqual(len(self.ws["source"]), 1000)
        self.assertEqual(calculate_progress(self.ws)["pending"], 300)
        self.assertEqual(len(self.ws["history"]), 0)

    def test_fields(self):
        for field in self.ws["schema"]:
            self.assertEqual(len(filter_decisions(self.ws, field=field)), 75)

    def test_pages(self):
        for size in (10, 25, 50, 100):
            parts = [queue_page(self.rows, p, size)[0] for p in range(1, 301 // size + 1)]
            pd.testing.assert_frame_equal(pd.concat(parts), self.rows)

    def test_last_page(self):
        rows = filter_decisions(self.ws, field="intent")
        part, page, count = queue_page(rows, 99, 50)
        self.assertEqual((len(part), page, count), (25, 2, 2))
        self.assertEqual(queue_page(rows.iloc[:0], 5, 25)[0].shape[0], 0)

    def test_search_and_save(self):
        row = queue_page(self.rows, 2, 25)[0].iloc[0]
        self.resolve(row)
        found = filter_decisions(self.ws, status="Resolved", search=row.record_id.lower())
        self.assertEqual(found.index.tolist(), [row.name])
        self.assertEqual(calculate_progress(self.ws)["progress"], 0.33)

    def test_reopen_restore(self):
        row = self.rows.iloc[0]
        self.resolve(row)
        reopen_decision(self.ws, row.record_id, row.field)
        restored = restore_session_backup(create_session_backup(self.ws, NAME))
        self.assertEqual(restored["workspace_name"], NAME)
        self.assertEqual(restored["progress"]["pending"], 300)
        self.assertEqual(restored["workspace"]["history"], self.ws["history"])

    def test_full_recovery_and_export(self):
        for row in self.rows.itertuples():
            self.resolve(row)
        restored = restore_session_backup(create_session_backup(self.ws, NAME))
        self.assertEqual(restored["progress"]["resolved"], 300)
        final = generate_final_dataset(restored["workspace"])
        expected = pd.read_csv(DATA / "reviewer_a.csv", dtype=str, keep_default_na=False)
        pd.testing.assert_frame_equal(final.sort_values("record_id").reset_index(drop=True),
                                     expected.sort_values("record_id").reset_index(drop=True))

    def test_export_lock(self):
        self.resolve(self.rows.iloc[0])
        with self.assertRaisesRegex(ValueError, "299"):
            generate_final_dataset(self.ws)

    def test_dashboard(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                default_timeout=60).run()
        app.radio[0].set_value("Adjudication Workspace").run()
        app.radio(key="adj_mode").set_value(NAME).run()
        self.assertEqual(len(app.session_state["adj_workspace"]["decisions"]), 6)
        app.button(key="adj_start_expanded").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        self.assertEqual(len(app.session_state["adj_workspace"]["decisions"]), 300)

        def select(label):
            return next(s for s in app.selectbox if s.label == label)

        select("Queue page").select(2).run()
        self.assertEqual(len(select("Select a disagreement to review").options), 25)
        select("Annotation field").select("intent").run()
        self.assertEqual(select("Queue page").value, 1)
        self.assertEqual(len(select("Queue page").options), 3)
        self.assertFalse(app.exception)
