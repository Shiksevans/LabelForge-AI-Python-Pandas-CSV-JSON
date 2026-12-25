"""LabelForge AI - Interactive adjudication utilities."""

from __future__ import annotations

import json
import tempfile

from pathlib import Path

import pandas as pd

from src.adjudicate import adjudicate

from src.agreement_utils import (
    load_demo_datasets,
    run_agreement_analysis,
)

from src.schema_config import (
    DEFAULT_ALLOWED,
    validate_schema,
)


# CREATE ADJUDICATION WORKSPACE

def create_workspace(
    source,
    reviewer_a,
    reviewer_b,
    schema=None,
):

    active_schema = (
        DEFAULT_ALLOWED
        if schema is None
        else schema
    )

    validated_schema = validate_schema({
        field: sorted(labels)
        for field, labels in active_schema.items()
    })

    source_columns = ["record_id", "text"]

    annotation_columns = [
        *source_columns,
        *validated_schema.keys(),
    ]

    for name, dataset, columns in [
        ("Source", source, source_columns),
        ("Reviewer A", reviewer_a, annotation_columns),
        ("Reviewer B", reviewer_b, annotation_columns),
    ]:

        missing = [
            column
            for column in columns
            if column not in dataset.columns
        ]

        if missing:
            raise ValueError(
                f"{name} is missing columns: {missing}"
            )

        if dataset.empty:
            raise ValueError(
                f"{name} dataset is empty."
            )

        if dataset.columns.duplicated().any():
            raise ValueError(
                f"{name} contains duplicate columns."
            )

    source = source[source_columns].copy()

    reviewer_a = reviewer_a[
        annotation_columns
    ].copy()

    reviewer_b = reviewer_b[
        annotation_columns
    ].copy()

    result = run_agreement_analysis(
        source,
        reviewer_a,
        reviewer_b,
        schema=validated_schema,
    )

    summary = result["summary"]

    if (
        summary["status"] != "COMPLETE"
        or summary["validation_issues"] != 0
    ):
        raise ValueError(
            "Both reviewer datasets must be complete "
            "and valid before adjudication."
        )

    decisions = result["disagreements"].copy()

    decisions.reset_index(
        drop=True,
        inplace=True,
    )

    return {
        "source": source,
        "reviewer_a": reviewer_a,
        "reviewer_b": reviewer_b,
        "schema": validated_schema,
        "decisions": decisions,
        "summary": summary,
        "history": [],
    }


# LOAD DEMONSTRATION WORKSPACE

def create_demo_workspace():

    source, reviewer_a, reviewer_b = (
        load_demo_datasets()
    )

    return create_workspace(
        source,
        reviewer_a,
        reviewer_b,
    )


# CALCULATE PROGRESS

def calculate_progress(workspace):

    decisions = workspace["decisions"]

    total = len(decisions)

    resolved = int(
        decisions["adjudication_status"]
        .eq("resolved")
        .sum()
    )

    pending = total - resolved

    percentage = (
        round(resolved / total * 100, 2)
        if total
        else 100.0
    )

    return {
        "total": total,
        "resolved": resolved,
        "pending": pending,
        "progress": percentage,
        "complete": pending == 0,
    }


# LOCATE A SPECIFIC DISAGREEMENT

def find_decision(workspace, record_id, field):

    decisions = workspace["decisions"]

    mask = (
        decisions["record_id"].eq(record_id)
        &
        decisions["field"].eq(field)
    )

    matches = decisions.index[mask].tolist()

    if len(matches) != 1:
        raise ValueError(
            f"Expected one disagreement for "
            f"{record_id} / {field}."
        )

    return matches[0]


# SAVE OR UPDATE A DECISION

def save_decision(
    workspace,
    record_id,
    field,
    final_label,
    rationale,
):

    schema = workspace["schema"]

    if field not in schema:
        raise ValueError(
            f"Unknown annotation field: {field}"
        )

    if final_label not in schema[field]:
        raise ValueError(
            f"Invalid label for {field}: {final_label}"
        )

    if not isinstance(rationale, str) or not rationale.strip():
        raise ValueError(
            "A decision rationale is required."
        )

    index = find_decision(
        workspace,
        record_id,
        field,
    )

    decisions = workspace["decisions"]

    previous_label = decisions.at[
        index,
        "adjudicated_label",
    ]

    previous_status = decisions.at[
        index,
        "adjudication_status",
    ]

    previous_rationale = decisions.at[
        index,
        "adjudication_rationale",
    ]

    decisions.at[
        index,
        "adjudicated_label",
    ] = final_label

    decisions.at[
        index,
        "adjudication_rationale",
    ] = rationale.strip()

    decisions.at[
        index,
        "adjudication_status",
    ] = "resolved"

    workspace["history"].append({
        "event": len(workspace["history"]) + 1,
        "record_id": record_id,
        "field": field,
        "action": (
            "updated"
            if previous_status == "resolved"
            else "resolved"
        ),
        "previous_label": previous_label,
        "previous_rationale": previous_rationale,
        "final_label": final_label,
        "rationale": rationale.strip(),
    })

    return calculate_progress(workspace)


# REOPEN A DECISION

def reopen_decision(
    workspace,
    record_id,
    field,
):

    index = find_decision(
        workspace,
        record_id,
        field,
    )

    decisions = workspace["decisions"]

    if decisions.at[
        index,
        "adjudication_status",
    ] != "resolved":
        raise ValueError(
            "This disagreement is already pending."
        )

    previous_label = decisions.at[
        index,
        "adjudicated_label",
    ]

    previous_rationale = decisions.at[
        index,
        "adjudication_rationale",
    ]

    decisions.at[
        index,
        "adjudication_status",
    ] = "pending"

    decisions.at[
        index,
        "adjudicated_label",
    ] = ""

    decisions.at[
        index,
        "adjudication_rationale",
    ] = ""

    workspace["history"].append({
        "event": len(workspace["history"]) + 1,
        "record_id": record_id,
        "field": field,
        "action": "reopened",
        "previous_label": previous_label,
        "previous_rationale": previous_rationale,
        "final_label": "",
        "rationale": "",
    })

    return calculate_progress(workspace)


# FILTER DISAGREEMENTS

def filter_decisions(
    workspace,
    status="All",
    field="All",
    search="",
):

    decisions = workspace["decisions"].copy()

    if status != "All":

        decisions = decisions[
            decisions["adjudication_status"].eq(
                status.lower()
            )
        ]

    if field != "All":

        decisions = decisions[
            decisions["field"].eq(field)
        ]

    if search.strip():

        query = search.strip()

        decisions = decisions[
            decisions["record_id"].str.contains(
                query,
                case=False,
                regex=False,
                na=False,
            )
            |
            decisions["text"].str.contains(
                query,
                case=False,
                regex=False,
                na=False,
            )
        ]

    return decisions


# EXPORT CURRENT DECISIONS

def export_decisions(workspace):

    return workspace["decisions"].to_csv(
        index=False
    ).encode("utf-8-sig")


# EXPORT DECISION HISTORY

def export_history(workspace):

    history = pd.DataFrame(
        workspace["history"],
        columns=[
            "event",
            "record_id",
            "field",
            "action",
            "previous_label",
            "previous_rationale",
            "final_label",
            "rationale",
        ],
    )

    return history.to_csv(
        index=False
    ).encode("utf-8-sig")


# GENERATE FINAL DATASET

def generate_final_dataset(workspace):

    progress = calculate_progress(workspace)

    if not progress["complete"]:
        raise ValueError(
            f"Export blocked. "
            f"{progress['pending']} decisions remain pending."
        )

    with tempfile.TemporaryDirectory() as temp:

        folder = Path(temp)

        source_path = folder / "source.csv"
        reviewer_a_path = folder / "reviewer_a.csv"
        reviewer_b_path = folder / "reviewer_b.csv"

        decisions_path = folder / "decisions.csv"
        output_path = folder / "final_dataset.csv"
        schema_path = folder / "schema.json"

        workspace["source"].to_csv(
            source_path,
            index=False,
            encoding="utf-8",
        )

        workspace["reviewer_a"].to_csv(
            reviewer_a_path,
            index=False,
            encoding="utf-8",
        )

        workspace["reviewer_b"].to_csv(
            reviewer_b_path,
            index=False,
            encoding="utf-8",
        )

        workspace["decisions"].to_csv(
            decisions_path,
            index=False,
            encoding="utf-8",
        )

        serializable_schema = {
            field: sorted(labels)
            for field, labels
            in workspace["schema"].items()
        }

        schema_path.write_text(
            json.dumps(
                serializable_schema,
                indent=2,
            ),
            encoding="utf-8",
        )

        success = adjudicate(
            source_path,
            reviewer_a_path,
            reviewer_b_path,
            decisions_path,
            output_path,
            schema=schema_path,
        )

        if not success or not output_path.exists():
            raise ValueError(
                "Final dataset generation failed."
            )

        final = pd.read_csv(
            output_path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )

        if len(final) != len(workspace["source"]):
            raise ValueError(
                "Final dataset record count mismatch."
            )

        return final


# DOWNLOAD FINAL DATASET

def export_final_dataset(workspace):

    final = generate_final_dataset(workspace)

    return final.to_csv(
        index=False
    ).encode("utf-8-sig")