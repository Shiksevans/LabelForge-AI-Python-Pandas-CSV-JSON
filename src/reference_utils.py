"""LabelForge AI - Reference evaluation utilities."""

from __future__ import annotations

import json
import tempfile
import zipfile

from io import BytesIO
from pathlib import Path

import pandas as pd

from src.compare_to_reference import compare_to_reference
from src.schema_config import DEFAULT_ALLOWED, load_schema


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


REPORT_FILES = {
    "metrics": "field_agreement.csv",
    "confusion": "confusion_matrices.csv",
    "disagreements": "disagreements.csv",
    "issues": "validation_issues.csv",
}


# LOAD DEMONSTRATION DATASETS

def load_reference_demo(
    simulate_errors=False,
    incomplete_demo=False,
):

    if simulate_errors and incomplete_demo:
        raise ValueError("Select only one demonstration mode.")

    annotation_filename = (
        "unlabeled_batch.csv"
        if incomplete_demo
        else "adjudicated_dataset.csv"
    )

    annotations = pd.read_csv(
        DATA_DIR / annotation_filename,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )

    reference = pd.read_csv(
        DATA_DIR / "annotation_dataset.csv",
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )

    if simulate_errors:

        # Controlled synthetic error demonstration.
        # Start from the reference to guarantee exactly
        # twelve deliberately introduced mismatches.
        annotations = reference.copy(deep=True)

        changes = [
            ("LF001", "intent"),
            ("LF002", "sentiment"),
            ("LF003", "urgency"),
            ("LF004", "review_required"),
            ("LF005", "intent"),
            ("LF006", "sentiment"),
            ("LF007", "urgency"),
            ("LF008", "review_required"),
            ("LF009", "intent"),
            ("LF010", "sentiment"),
            ("LF011", "urgency"),
            ("LF012", "review_required"),
        ]

        for record_id, field in changes:

            mask = annotations["record_id"] == record_id

            if mask.sum() != 1:
                raise ValueError(
                    f"Expected one record for {record_id}."
                )

            reference_values = reference.loc[
                reference["record_id"] == record_id,
                field,
            ]

            if len(reference_values) != 1:
                raise ValueError(
                    f"Missing reference for {record_id}."
                )

            original = reference_values.iloc[0]

            alternatives = sorted(
                DEFAULT_ALLOWED[field] - {original}
            )

            annotations.loc[mask, field] = alternatives[0]

    return annotations, reference


# READ GENERATED REPORTS

def read_reference_report(path: Path):

    return pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )


# CALCULATE SUMMARY STATISTICS

def calculate_reference_summary(metrics, validation):

    total_pairs = int(
        pd.to_numeric(metrics["paired_valid_n"]).sum()
    )

    matches = int(
        pd.to_numeric(metrics["matches"]).sum()
    )

    disagreements = int(
        pd.to_numeric(metrics["disagreements"]).sum()
    )

    reference_rows = int(
        validation["reference_row_count"]
    )

    exact_rows = int(
        validation["exact_match_on_all_fields_rows"]
    )

    valid_rows = int(
        validation["annotation_complete_valid_rows"]
    )

    agreement_rate = (
        round(matches / total_pairs * 100, 2)
        if total_pairs
        else None
    )

    exact_record_rate = (
        round(exact_rows / reference_rows * 100, 2)
        if reference_rows
        else None
    )

    expected_pairs = reference_rows * len(metrics)

    coverage_rate = (
        round(total_pairs / expected_pairs * 100, 2)
        if expected_pairs
        else None
    )

    kappa_values = pd.to_numeric(
        metrics["cohens_kappa_vs_reference"],
        errors="coerce",
    ).dropna()

    mean_kappa = (
        round(float(kappa_values.mean()), 4)
        if not kappa_values.empty
        else None
    )

    return {
        "status": validation["status"],
        "reference_records": reference_rows,
        "annotation_records": int(
            validation["annotation_row_count"]
        ),
        "valid_records": valid_rows,
        "exact_matching_records": exact_rows,
        "exact_record_rate": exact_record_rate,
        "annotation_fields": len(metrics),
        "expected_labels": expected_pairs,
        "compared_labels": total_pairs,
        "matching_labels": matches,
        "mismatched_labels": disagreements,
        "agreement_rate": agreement_rate,
        "coverage_rate": coverage_rate,
        "mean_field_kappa": mean_kappa,
        "defined_kappa_fields": len(kappa_values),
        "validation_issues": validation["issues_count"],
    }


# CREATE CONFUSION MATRIX

def build_reference_matrix(
    confusion,
    field,
    schema=None,
):

    active_schema = (
        DEFAULT_ALLOWED
        if schema is None
        else schema
    )

    if field not in active_schema:
        raise ValueError(
            f"Unknown annotation field: {field}"
        )

    labels = sorted(active_schema[field])

    selected = confusion[
        confusion["field"] == field
    ].copy()

    matrix = pd.DataFrame(
        0,
        index=labels,
        columns=labels,
        dtype=int,
    )

    for row in selected.itertuples(index=False):

        annotation = row.annotation_label
        reference = row.reference_label

        if annotation not in labels or reference not in labels:
            raise ValueError(
                f"Unexpected label in {field} matrix."
            )

        matrix.loc[annotation, reference] += int(
            row.count
        )

    matrix.index.name = "Annotation"
    matrix.columns.name = "Reference"

    return matrix


# BUILD DOWNLOADABLE ZIP ARCHIVE

def build_reference_archive(report_dir, summary):

    buffer = BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        filenames = [
            "field_agreement.csv",
            "confusion_matrices.csv",
            "disagreements.csv",
            "validation_issues.csv",
            "validation_report.json",
            "agreement_report.md",
        ]

        for filename in filenames:

            path = report_dir / filename

            if path.exists():

                archive.write(
                    path,
                    arcname=filename,
                )

        archive.writestr(
            "reference_summary.json",
            json.dumps(
                summary,
                indent=2,
                ensure_ascii=False,
            ),
        )

    return buffer.getvalue()


# EXECUTE REFERENCE EVALUATION

def run_reference_analysis(
    annotations,
    reference,
    schema=None,
    scenario="Uploaded datasets",
):

    active_schema = (
        DEFAULT_ALLOWED
        if schema is None
        else schema
    )

    with tempfile.TemporaryDirectory() as temp:

        workspace = Path(temp)

        annotations_path = workspace / "annotations.csv"
        reference_path = workspace / "reference.csv"
        report_dir = workspace / "reports"

        annotations.to_csv(
            annotations_path,
            index=False,
            encoding="utf-8",
        )

        reference.to_csv(
            reference_path,
            index=False,
            encoding="utf-8",
        )

        schema_path = None

        if schema is not None:

            schema_path = workspace / "schema.json"

            serializable_schema = {
                field: sorted(labels)
                for field, labels in schema.items()
            }

            schema_path.write_text(
                json.dumps(
                    serializable_schema,
                    indent=2,
                ),
                encoding="utf-8",
            )

            active_schema = load_schema(schema_path)

        validation = compare_to_reference(
            annotations_path,
            reference_path,
            report_dir,
            schema=schema_path,
        )

        reports = {}

        for key, filename in REPORT_FILES.items():

            reports[key] = read_reference_report(
                report_dir / filename
            )

        metrics = reports["metrics"].copy()

        numeric_columns = [
            "source_reference_rows",
            "paired_valid_n",
            "matches",
            "disagreements",
            "exact_agreement_percent",
            "cohens_kappa_vs_reference",
        ]

        for column in numeric_columns:

            metrics[column] = pd.to_numeric(
                metrics[column],
                errors="coerce",
            )

        reports["metrics"] = metrics

        summary = calculate_reference_summary(
            metrics,
            validation,
        )

        summary["scenario"] = scenario

        summary["interpretation"] = (
            "Results measure agreement with the selected "
            "reference labels. They do not independently "
            "establish objective annotation accuracy."
        )

        validation = validation.copy()

        validation["annotations_path"] = "annotations.csv"
        validation["reference_path"] = "reference.csv"

        validation["scenario"] = scenario

        validation["note"] = summary["interpretation"]

        (report_dir / "validation_report.json").write_text(
            json.dumps(
                validation,
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        archive = build_reference_archive(
            report_dir,
            summary,
        )

        return {
            "summary": summary,
            "metrics": metrics,
            "confusion": reports["confusion"],
            "disagreements": reports["disagreements"],
            "issues": reports["issues"],
            "validation": validation,
            "schema": active_schema,
            "archive": archive,
        }


# RUN DEMONSTRATION MODE

def run_reference_demo(
    simulate_errors=False,
    incomplete_demo=False,
):

    annotations, reference = load_reference_demo(
        simulate_errors=simulate_errors,
        incomplete_demo=incomplete_demo,
    )

    if incomplete_demo:
        scenario = "Incomplete annotation demonstration"

    elif simulate_errors:
        scenario = (
            "Synthetic reference copy with "
            "12 deliberately introduced mismatches"
        )

    else:
        scenario = (
            "Adjudicated annotations compared "
            "against the synthetic reference"
        )

    return run_reference_analysis(
        annotations,
        reference,
        scenario=scenario,
    )
