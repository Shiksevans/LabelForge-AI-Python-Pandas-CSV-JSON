"""Automated tests for LabelForge AI session recovery."""

import json
import unittest

from src.adjudication_utils import (
    create_demo_workspace,
    calculate_progress,
    save_decision,
    reopen_decision,
)

from src.session_utils import (
    create_session_backup,
    restore_session_backup,
    generate_backup_filename,
)


class SessionRecoveryTests(unittest.TestCase):

    def setUp(self):

        self.workspace = create_demo_workspace()

        save_decision(
            self.workspace,
            "LF012",
            "intent",
            "account_access",
            "Authentication relates to account security.",
        )

        self.backup = create_session_backup(
            self.workspace,
            "Synthetic Demonstration",
        )

    def modified_backup(self):

        return json.loads(
            self.backup.decode("utf-8")
        )

    def encode_backup(self, data):

        return json.dumps(data).encode("utf-8")

    # 01 - Backup creation

    def test_backup_creation(self):

        self.assertIsInstance(self.backup, bytes)

        backup = self.modified_backup()

        self.assertEqual(
            backup["application"],
            "LabelForge AI",
        )

        self.assertEqual(
            backup["version"],
            "1.0",
        )

    # 02 - Successful session restoration

    def test_session_restoration(self):

        restored = restore_session_backup(
            self.backup
        )

        self.assertEqual(
            restored["workspace_name"],
            "Synthetic Demonstration",
        )

        self.assertEqual(
            restored["progress"]["resolved"],
            1,
        )

        self.assertEqual(
            restored["progress"]["pending"],
            5,
        )

        self.assertEqual(
            restored["progress"]["progress"],
            16.67,
        )

    # 03 - Dataset preservation

    def test_dataset_preservation(self):

        restored = restore_session_backup(
            self.backup
        )["workspace"]

        for key in [
            "source",
            "reviewer_a",
            "reviewer_b",
            "decisions",
        ]:

            with self.subTest(dataset=key):

                self.assertTrue(
                    self.workspace[key].equals(
                        restored[key]
                    )
                )

    # 04 - History preservation

    def test_history_preservation(self):

        restored = restore_session_backup(
            self.backup
        )["workspace"]

        self.assertEqual(
            self.workspace["history"],
            restored["history"],
        )

    # 05 - Corrupted JSON rejection

    def test_corrupted_json_rejected(self):

        with self.assertRaises(ValueError):

            restore_session_backup(
                b"invalid-json-content"
            )

    # 06 - Incorrect application rejection

    def test_wrong_application_rejected(self):

        backup = self.modified_backup()

        backup["application"] = "Unknown Application"

        with self.assertRaises(ValueError):

            restore_session_backup(
                self.encode_backup(backup)
            )

    # 07 - Unsupported backup version

    def test_unsupported_version_rejected(self):

        backup = self.modified_backup()

        backup["version"] = "999.0"

        with self.assertRaises(ValueError):

            restore_session_backup(
                self.encode_backup(backup)
            )

    # 08 - Inconsistent progress rejection

    def test_inconsistent_progress_rejected(self):

        backup = self.modified_backup()

        backup["progress"]["resolved"] = 999

        with self.assertRaises(ValueError):

            restore_session_backup(
                self.encode_backup(backup)
            )

    # 09 - Edited and reopened decision recovery

    def test_reopened_decision_recovery(self):

        save_decision(
            self.workspace,
            "LF012",
            "intent",
            "technical_support",
            "Updated demonstration decision.",
        )

        reopen_decision(
            self.workspace,
            "LF012",
            "intent",
        )

        backup = create_session_backup(
            self.workspace
        )

        restored = restore_session_backup(
            backup
        )["workspace"]

        progress = calculate_progress(restored)

        self.assertEqual(progress["resolved"], 0)
        self.assertEqual(progress["pending"], 6)

        self.assertEqual(
            len(restored["history"]),
            3,
        )

        self.assertEqual(
            restored["history"],
            self.workspace["history"],
        )

    # 10 - Backup filename generation

    def test_backup_filename(self):

        filename = generate_backup_filename()

        self.assertRegex(
            filename,
            r"^LabelForge_Workspace_\d{8}_\d{6}\.json$",
        )


if __name__ == "__main__":
    unittest.main()