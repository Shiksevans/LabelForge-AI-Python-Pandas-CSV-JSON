"""LabelForge AI - Workspace backup and recovery utilities."""

from __future__ import annotations

import json

from datetime import datetime, timezone

import pandas as pd

from src.adjudication_utils import (
    create_workspace,
    calculate_progress,
    save_decision,
    reopen_decision,
)

from src.schema_config import validate_schema


APPLICATION_NAME = "LabelForge AI"
BACKUP_VERSION = "1.0"

MAX_BACKUP_SIZE = 10 * 1024 * 1024
MAX_RECORDS = 50000
MAX_HISTORY_EVENTS = 10000
MAX_FIELDS = 98


# CREATE WORKSPACE BACKUP

def create_session_backup(
    workspace,
    workspace_name="Adjudication Workspace",
):

    schema = {
        field: sorted(labels)
        for field, labels in workspace["schema"].items()
    }

    backup = {
        "application": APPLICATION_NAME,
        "version": BACKUP_VERSION,
        "created_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "workspace_name": workspace_name,
        "schema": schema,
        "source": workspace["source"].to_dict(
            orient="records"
        ),
        "reviewer_a": workspace["reviewer_a"].to_dict(
            orient="records"
        ),
        "reviewer_b": workspace["reviewer_b"].to_dict(
            orient="records"
        ),
        "decisions": workspace["decisions"].to_dict(
            orient="records"
        ),
        "history": workspace["history"],
        "progress": calculate_progress(workspace),
    }

    if len(backup["history"]) > MAX_HISTORY_EVENTS:
        raise ValueError(
            "Workspace exceeds the recovery history limit."
        )

    if len(schema) > MAX_FIELDS:
        raise ValueError(
            "Workspace exceeds the recovery field limit."
        )

    for key in ("source", "reviewer_a", "reviewer_b"):

        if len(backup[key]) > MAX_RECORDS:
            raise ValueError(
                "Workspace exceeds the recovery record limit."
            )

    content = json.dumps(
        backup,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    ).encode("utf-8")

    if len(content) > MAX_BACKUP_SIZE:
        raise ValueError(
            "Workspace backup exceeds the 10 MB limit."
        )

    return content


# VALIDATE BACKUP STRUCTURE

def validate_backup_structure(backup):

    if not isinstance(backup, dict):
        raise ValueError(
            "Backup must contain a JSON object."
        )

    required = {
        "application",
        "version",
        "created_at_utc",
        "workspace_name",
        "schema",
        "source",
        "reviewer_a",
        "reviewer_b",
        "decisions",
        "history",
        "progress",
    }

    missing = required - set(backup)

    if missing:
        raise ValueError(
            f"Missing backup sections: {sorted(missing)}"
        )

    if backup["application"] != APPLICATION_NAME:
        raise ValueError(
            "This is not a LabelForge AI backup."
        )

    if backup["version"] != BACKUP_VERSION:
        raise ValueError(
            "Unsupported backup version."
        )

    if not isinstance(
        backup["workspace_name"], str
    ) or not backup["workspace_name"].strip():
        raise ValueError(
            "Invalid workspace name."
        )

    if not isinstance(backup["progress"], dict):
        raise ValueError(
            "Invalid progress information."
        )

    if not isinstance(backup["history"], list):
        raise ValueError(
            "Invalid decision history."
        )

    if len(backup["history"]) > MAX_HISTORY_EVENTS:
        raise ValueError(
            "Too many history events."
        )

    if not isinstance(backup["decisions"], list):
        raise ValueError(
            "Invalid decision records."
        )

    for key in [
        "source",
        "reviewer_a",
        "reviewer_b",
    ]:

        records = backup[key]

        if not isinstance(records, list) or not records:
            raise ValueError(
                f"Invalid or empty dataset: {key}"
            )

        if len(records) > MAX_RECORDS:
            raise ValueError(
                f"Too many records in {key}."
            )

        if not all(
            isinstance(row, dict)
            for row in records
        ):
            raise ValueError(
                f"Invalid record structure in {key}."
            )

    schema = validate_schema(backup["schema"])

    if len(schema) > MAX_FIELDS:
        raise ValueError(
            "Too many annotation fields."
        )

    return schema


# VALIDATE SAVED DATASETS

def restore_dataframe(records, columns):

    expected = set(columns)

    for row in records:

        if set(row) != expected:
            raise ValueError(
                "Dataset columns do not match the schema."
            )

        if not all(
            isinstance(value, str)
            for value in row.values()
        ):
            raise ValueError(
                "Dataset values must contain text."
            )

    return pd.DataFrame(
        records,
        columns=columns,
    )


# REPLAY DECISION HISTORY

def replay_history(workspace, history):

    for number, event in enumerate(history, start=1):

        if not isinstance(event, dict):
            raise ValueError(
                "Invalid history event."
            )

        if event.get("event") != number:
            raise ValueError(
                "History event sequence is inconsistent."
            )

        record_id = event.get("record_id")
        field = event.get("field")
        action = event.get("action")

        if not isinstance(record_id, str):
            raise ValueError("Invalid record ID.")

        if not isinstance(field, str):
            raise ValueError("Invalid annotation field.")

        if action in ("resolved", "updated"):

            label = event.get("final_label")
            rationale = event.get("rationale")

            if not isinstance(label, str):
                raise ValueError(
                    "Invalid saved annotation label."
                )

            save_decision(
                workspace,
                record_id,
                field,
                label,
                rationale,
            )

        elif action == "reopened":

            reopen_decision(
                workspace,
                record_id,
                field,
            )

        else:

            raise ValueError(
                f"Unknown history action: {action}"
            )

        reconstructed_event = workspace["history"][-1]

        if reconstructed_event != event:
            raise ValueError(
                f"Inconsistent history event: {number}"
            )

    return workspace


# RESTORE A WORKSPACE

def restore_session_backup(content):

    if not isinstance(content, bytes):
        raise ValueError(
            "Backup must be uploaded as bytes."
        )

    if not content:
        raise ValueError(
            "The backup file is empty."
        )

    if len(content) > MAX_BACKUP_SIZE:
        raise ValueError(
            "Backup exceeds the 10 MB limit."
        )

    try:

        backup = json.loads(
            content.decode("utf-8-sig")
        )

    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        RecursionError,
    ) as error:

        raise ValueError(
            "Invalid or corrupted JSON backup."
        ) from error

    schema = validate_backup_structure(backup)

    source_columns = ["record_id", "text"]

    annotation_columns = [
        *source_columns,
        *schema.keys(),
    ]

    source = restore_dataframe(
        backup["source"],
        source_columns,
    )

    reviewer_a = restore_dataframe(
        backup["reviewer_a"],
        annotation_columns,
    )

    reviewer_b = restore_dataframe(
        backup["reviewer_b"],
        annotation_columns,
    )

    # Rebuild the workspace from its original datasets.

    workspace = create_workspace(
        source,
        reviewer_a,
        reviewer_b,
        schema=schema,
    )

    # Reapply saved decisions using existing validation.

    replay_history(
        workspace,
        backup["history"],
    )

    reconstructed_decisions = (
        workspace["decisions"].to_dict(
            orient="records"
        )
    )

    if reconstructed_decisions != backup["decisions"]:
        raise ValueError(
            "Saved decisions do not match decision history."
        )

    actual_progress = calculate_progress(workspace)

    if actual_progress != backup["progress"]:
        raise ValueError(
            "Saved progress does not match restored decisions."
        )

    return {
        "workspace": workspace,
        "workspace_name": backup["workspace_name"],
        "created_at_utc": backup["created_at_utc"],
        "progress": actual_progress,
        "version": backup["version"],
    }


# GENERATE BACKUP FILENAME

def generate_backup_filename():

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    return f"LabelForge_Workspace_{timestamp}.json"