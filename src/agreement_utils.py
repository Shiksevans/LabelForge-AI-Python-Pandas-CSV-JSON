"""LabelForge AI - Reviewer agreement processing utilities."""

from __future__ import annotations

import json
import tempfile
import zipfile

from io import BytesIO
from pathlib import Path

import pandas as pd

from src.compare_annotations import compare
from src.schema_config import DEFAULT_ALLOWED, load_schema


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


# REPORT FILE CONFIGURATION

REPORT_FILES = {
    "metrics": "field_agreement.csv",
    "confusion": "confusion_matrices.csv",
    "disagreements": "disagreements.csv",
    "issues": "validation_issues.csv",
}


# LOAD DEFAULT DEMONSTRATION DATA

def load_demo_datasets():

    filenames = [
        "unlabeled_source.csv",
        "simulated_annotator_a.csv",
        "simulated_annotator_b.csv",
    ]

    datasets = []

    for filename in filenames:

        path = DATA_DIR / filename

        if not path.exists():
            raise FileNotFoundError(
                f"Missing demonstration file: {filename}"
            )

        df = pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )

        datasets.append(df)

    return tuple(datasets)


# READ GENERATED REPORTS

def read_report_csv(path: Path) -> pd.DataFrame:

    return pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )


# CALCULATE OVERALL AGREEMENT

def calculate_agreement_summary(
    metrics: pd.DataFrame,
    validation: dict,
) -> dict:

    total_pairs = int(
        pd.to_numeric(metrics["paired_valid_n"]).sum()
    )

    matching = int(
        pd.to_numeric(metrics["matching_n"]).sum()
    )

    disagreements = int(
        pd.to_numeric(metrics["disagreement_n"]).sum()
    )

    agreement_rate = (
        round(matching / total_pairs * 100, 2)
        if total_pairs
        else None
    )

    kappa_values = pd.to_numeric(
        metrics["cohens_kappa"],
        errors="coerce",
    ).dropna()

    mean_kappa = (
        round(float(kappa_values.mean()), 4)
        if not kappa_values.empty
        else None
    )

    return {
        "status": validation["status"],
        "total_records": validation["source_row_count"],
        "total_fields": len(metrics),
        "total_pairs": total_pairs,
        "matching_labels": matching,
        "disagreements": disagreements,
        "agreement_rate": agreement_rate,
        "mean_field_kappa": mean_kappa,
        "defined_kappa_fields": len(kappa_values),
        "validation_issues": validation["issues_count"],
    }


# BUILD CONFUSION MATRIX

def build_confusion_matrix(
    confusion: pd.DataFrame,
    field: str,
    schema=None,
) -> pd.DataFrame:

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

        label_a = row.annotator_a_label
        label_b = row.annotator_b_label

        if label_a not in labels or label_b not in labels:
            raise ValueError(
                f"Unexpected confusion matrix label for {field}"
            )

        matrix.loc[label_a, label_b] += int(row.count)

    matrix.index.name = "Reviewer A"
    matrix.columns.name = "Reviewer B"

    return matrix


# PREPARE DOWNLOADABLE REPORT ARCHIVE

def build_report_archive(
    report_dir: Path,
    summary: dict,
) -> bytes:

    buffer = BytesIO()

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        for filename in [
            "field_agreement.csv",
            "confusion_matrices.csv",
            "disagreements.csv",
            "validation_issues.csv",
            "validation_report.json",
            "agreement_report.md",
        ]:

            path = report_dir / filename

            if path.exists():
                archive.write(
                    path,
                    arcname=filename,
                )

        archive.writestr(
            "agreement_summary.json",
            json.dumps(
                summary,
                indent=2,
                ensure_ascii=False,
            ),
        )

    return buffer.getvalue()


# EXECUTE REVIEWER COMPARISON

def run_agreement_analysis(
    source: pd.DataFrame,
    reviewer_a: pd.DataFrame,
    reviewer_b: pd.DataFrame,
    schema=None,
) -> dict:

    active_schema = (
        DEFAULT_ALLOWED
        if schema is None
        else schema
    )

    with tempfile.TemporaryDirectory() as temp:

        workspace = Path(temp)

        source_path = workspace / "source.csv"
        reviewer_a_path = workspace / "reviewer_a.csv"
        reviewer_b_path = workspace / "reviewer_b.csv"

        report_dir = workspace / "reports"

        source.to_csv(
            source_path,
            index=False,
            encoding="utf-8",
        )

        reviewer_a.to_csv(
            reviewer_a_path,
            index=False,
            encoding="utf-8",
        )

        reviewer_b.to_csv(
            reviewer_b_path,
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

        validation = compare(
            source_path,
            reviewer_a_path,
            reviewer_b_path,
            report_dir,
            schema=schema_path,
        )

        reports = {}

        for key, filename in REPORT_FILES.items():

            reports[key] = read_report_csv(
                report_dir / filename
            )

        metrics = reports["metrics"].copy()

        numeric_columns = [
            "source_rows",
            "paired_valid_n",
            "matching_n",
            "disagreement_n",
            "percent_agreement",
            "cohens_kappa",
        ]

        for column in numeric_columns:

            metrics[column] = pd.to_numeric(
                metrics[column],
                errors="coerce",
            )

        reports["metrics"] = metrics

        summary = calculate_agreement_summary(
            metrics,
            validation,
        )

        # Remove temporary machine paths from JSON exports.

        validation = validation.copy()

        validation["source_path"] = "source.csv"
        validation["annotator_a_path"] = "reviewer_a.csv"
        validation["annotator_b_path"] = "reviewer_b.csv"

        (report_dir / "validation_report.json").write_text(
            json.dumps(validation, indent=2),
            encoding="utf-8",
        )

        archive = build_report_archive(
            report_dir,
            summary,
        )

        return {
            "summary": summary,
            "metrics": reports["metrics"],
            "confusion": reports["confusion"],
            "disagreements": reports["disagreements"],
            "issues": reports["issues"],
            "validation": validation,
            "schema": active_schema,
            "archive": archive,
        }


# RUN DEMONSTRATION ANALYSIS

def run_demo_analysis():

    source, reviewer_a, reviewer_b = (
        load_demo_datasets()
    )

    return run_agreement_analysis(
        source,
        reviewer_a,
        reviewer_b,
    )