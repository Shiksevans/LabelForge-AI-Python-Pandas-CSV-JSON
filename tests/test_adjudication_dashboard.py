"""Automated tests for interactive adjudication."""

import unittest

from io import BytesIO
from pathlib import Path

import pandas as pd

from streamlit.testing.v1 import AppTest

from src.adjudication_utils import (
    create_workspace,
    create_demo_workspace,
    calculate_progress,
    save_decision,
    reopen_decision,
    filter_decisions,
    generate_final_dataset,
    export_decisions,
    export_history,
    export_final_dataset,
)


class AdjudicationDashboardTests(unittest.TestCase):

    def setUp(self):

        self.workspace = create_demo_workspace()

    def resolve_first(self):

        return save_decision(
            self.workspace,
            "LF012",
            "intent",
            "account_access",
            "Authentication relates to account security.",
        )

    def resolve_all(self):

        decisions = pd.read_csv(
            "examples/simulated_decisions.csv",
            dtype=str,
            keep_default_na=False,
        )

        for row in decisions.itertuples(index=False):

            save_decision(
                self.workspace,
                row.record_id,
                row.field,
                row.adjudicated_label,
                row.adjudication_rationale,
            )

    # 01 - Workspace initialization

    def test_workspace_initialization(self):

        progress = calculate_progress(
            self.workspace
        )

        self.assertEqual(progress["total"], 6)
        self.assertEqual(progress["pending"], 6)
        self.assertEqual(progress["resolved"], 0)
        self.assertEqual(progress["progress"], 0.0)
        self.assertFalse(progress["complete"])

    # 02 - Save a decision

    def test_save_decision(self):

        progress = self.resolve_first()

        self.assertEqual(progress["resolved"], 1)
        self.assertEqual(progress["pending"], 5)

        self.assertAlmostEqual(
            progress["progress"],
            16.67,
            places=2,
        )

        resolved = filter_decisions(
            self.workspace,
            status="Resolved",
        )

        self.assertEqual(
            resolved.iloc[0]["adjudicated_label"],
            "account_access",
        )

    # 03 - Reject invalid labels

    def test_invalid_label_rejected(self):

        with self.assertRaises(ValueError):

            save_decision(
                self.workspace,
                "LF012",
                "intent",
                "unknown_label",
                "Invalid label test.",
            )

        self.assertEqual(
            len(self.workspace["history"]),
            0,
        )

    # 04 - Require decision rationale

    def test_empty_rationale_rejected(self):

        with self.assertRaises(ValueError):

            save_decision(
                self.workspace,
                "LF012",
                "intent",
                "account_access",
                "   ",
            )

    # 05 - Update an existing decision

    def test_decision_editing(self):

        self.resolve_first()

        progress = save_decision(
            self.workspace,
            "LF012",
            "intent",
            "technical_support",
            "Updated demonstration decision.",
        )

        self.assertEqual(progress["resolved"], 1)

        self.assertEqual(
            len(self.workspace["history"]),
            2,
        )

        self.assertEqual(
            self.workspace["history"][-1]["action"],
            "updated",
        )

        self.assertEqual(
            self.workspace["history"][-1]["previous_label"],
            "account_access",
        )

    # 06 - Reopen a resolved decision

    def test_reopen_decision(self):

        self.resolve_first()

        progress = reopen_decision(
            self.workspace,
            "LF012",
            "intent",
        )

        self.assertEqual(progress["resolved"], 0)
        self.assertEqual(progress["pending"], 6)
        self.assertEqual(progress["progress"], 0.0)

        self.assertEqual(
            self.workspace["history"][-1]["action"],
            "reopened",
        )

    # 07 - Block premature final exports

    def test_export_locked_until_complete(self):

        with self.assertRaises(ValueError):

            generate_final_dataset(
                self.workspace
            )

        self.resolve_first()

        with self.assertRaises(ValueError):

            export_final_dataset(
                self.workspace
            )

    # 08 - Filter pending and resolved decisions

    def test_status_filter(self):

        self.resolve_first()

        resolved = filter_decisions(
            self.workspace,
            status="Resolved",
        )

        pending = filter_decisions(
            self.workspace,
            status="Pending",
        )

        self.assertEqual(len(resolved), 1)
        self.assertEqual(len(pending), 5)

    # 09 - Search and filter records

    def test_search_and_field_filter(self):

        result = filter_decisions(
            self.workspace,
            field="intent",
            search="LF012",
        )

        self.assertEqual(len(result), 1)

        self.assertEqual(
            result.iloc[0]["record_id"],
            "LF012",
        )

        urgency = filter_decisions(
            self.workspace,
            field="urgency",
        )

        self.assertEqual(len(urgency), 2)

    # 10 - Export decisions and history

    def test_decision_history_export(self):

        self.resolve_first()

        decisions = pd.read_csv(
            BytesIO(
                export_decisions(self.workspace)
            ),
            keep_default_na=False,
        )

        history = pd.read_csv(
            BytesIO(
                export_history(self.workspace)
            ),
            keep_default_na=False,
        )

        self.assertEqual(len(decisions), 6)
        self.assertEqual(len(history), 1)

        self.assertEqual(
            history.iloc[0]["action"],
            "resolved",
        )

    # 11 - Complete adjudication workflow

    def test_complete_adjudication(self):

        self.resolve_all()

        progress = calculate_progress(
            self.workspace
        )

        self.assertTrue(progress["complete"])
        self.assertEqual(progress["progress"], 100.0)
        self.assertEqual(progress["resolved"], 6)
        self.assertEqual(progress["pending"], 0)

    # 12 - Verify reproducible finalized dataset

    def test_final_dataset_reproducibility(self):

        self.resolve_all()

        final = pd.read_csv(
            BytesIO(
                export_final_dataset(self.workspace)
            ),
            dtype=str,
            keep_default_na=False,
        )

        existing = pd.read_csv(
            "data/adjudicated_dataset.csv",
            dtype=str,
            keep_default_na=False,
        )

        self.assertEqual(len(final), 60)

        pd.testing.assert_frame_equal(
            final,
            existing,
        )

    # 13 - Custom annotation schema

    def test_custom_schema_workspace(self):

        schema = {
            "accuracy": {
                "correct",
                "incorrect",
            }
        }

        source = pd.DataFrame({
            "record_id": ["LLM001", "LLM002"],
            "text": [
                "What is 2 + 2? Answer: 4.",
                "What is 3 + 3? Answer: 6.",
            ],
        })

        reviewer_a = source.copy()
        reviewer_b = source.copy()

        reviewer_a["accuracy"] = [
            "correct",
            "correct",
        ]

        reviewer_b["accuracy"] = [
            "incorrect",
            "correct",
        ]

        workspace = create_workspace(
            source,
            reviewer_a,
            reviewer_b,
            schema=schema,
        )

        progress = calculate_progress(workspace)

        self.assertEqual(progress["total"], 1)

        save_decision(
            workspace,
            "LLM001",
            "accuracy",
            "correct",
            "The arithmetic answer is correct.",
        )

        final = generate_final_dataset(workspace)

        self.assertEqual(
            final.iloc[0]["accuracy"],
            "correct",
        )

        self.assertEqual(len(final), 2)

    # 14 - Interactive dashboard and decision saving

    def test_interactive_dashboard(self):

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
            "Adjudication Workspace"
        ).run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        self.assertEqual(
            next(m.value for m in app.metric if m.label == 'Total Disagreements'),
            "6",
        )

        self.assertEqual(
            next(m.value for m in app.metric if m.label == 'Resolved'),
            "0",
        )

        label_selector = next(
            item for item in app.selectbox
            if item.label == "Select final annotation label"
        )

        label_selector.select("account_access")

        app.text_area[0].set_value(
            "Authentication concerns account security."
        )

        save_button = next(
            button for button in app.button
            if button.label == "Save decision"
        )

        save_button.click().run()

        self.assertFalse(app.exception)
        self.assertFalse(app.error)

        self.assertEqual(
            next(m.value for m in app.metric if m.label == 'Resolved'),
            "1",
        )

        self.assertEqual(
            next(m.value for m in app.metric if m.label == 'Pending'),
            "5",
        )

        self.assertEqual(
            next(m.value for m in app.metric if m.label == 'Completion'),
            "16.67%",
        )


if __name__ == "__main__":
    unittest.main()