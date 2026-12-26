"""LabelForge AI - Centralized export utilities."""

from __future__ import annotations

import json
import zipfile

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import pandas as pd

from openpyxl.styles import (
    Alignment,
    Font,
    PatternFill,
)

from openpyxl.utils import get_column_letter

from src.agreement_utils import run_demo_analysis
from src.reference_utils import run_reference_demo

from src.dashboard_utils import (
    validate_uploaded_dataset,
    calculate_quality_metrics,
)


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


# AVAILABLE DATASETS

DATASETS = {
    "Reference Dataset": "annotation_dataset.csv",
    "Adjudicated Dataset": "adjudicated_dataset.csv",
    "Simulated Reviewer A": "simulated_annotator_a.csv",
    "Simulated Reviewer B": "simulated_annotator_b.csv",
    "Unlabeled Source": "unlabeled_source.csv",
}


# LOAD DATASETS

def load_export_dataset(dataset_name):

    if dataset_name not in DATASETS:
        raise ValueError(
            f"Unknown dataset: {dataset_name}"
        )

    path = DATA_DIR / DATASETS[dataset_name]

    if not path.exists():
        raise FileNotFoundError(
            f"Dataset unavailable: {path.name}"
        )

    return pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )


# GENERATE TIMESTAMP

def export_timestamp():

    return datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")


# CSV EXPORT

def dataframe_to_csv(df):

    return df.to_csv(
        index=False
    ).encode("utf-8-sig")


# JSON EXPORT

def dictionary_to_json(data):

    return json.dumps(
        data,
        indent=2,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


# PROFESSIONAL EXCEL FORMATTING

def format_worksheet(worksheet):

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="0F172A",
    )

    alternate_fill = PatternFill(
        fill_type="solid",
        fgColor="F0FDFA",
    )

    header_font = Font(
        name="Calibri",
        bold=True,
        color="FFFFFF",
        size=11,
    )

    for cell in worksheet[1]:

        cell.fill = header_fill
        cell.font = header_font

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )

    worksheet.row_dimensions[1].height = 32

    worksheet.freeze_panes = "A2"

    worksheet.auto_filter.ref = worksheet.dimensions

    worksheet.sheet_view.showGridLines = False

    for row in worksheet.iter_rows(min_row=2):

        for cell in row:

            if cell.row % 2 == 0:
                cell.fill = alternate_fill

            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True,
            )

    for column in worksheet.columns:

        column_number = column[0].column

        letter = get_column_letter(column_number)

        maximum_length = max(
            len(str(cell.value))
            if cell.value is not None
            else 0
            for cell in column
        )

        worksheet.column_dimensions[letter].width = min(
            max(maximum_length + 4, 16),
            65,
        )


# MULTI-SHEET EXCEL EXPORT

def create_excel_workbook(sheets):

    if not sheets:
        raise ValueError(
            "At least one worksheet is required."
        )

    buffer = BytesIO()

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl",
    ) as writer:

        for sheet_name, df in sheets.items():

            if not isinstance(df, pd.DataFrame):
                raise TypeError(
                    "Worksheet contents must be DataFrames."
                )

            df.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False,
            )

            worksheet = writer.sheets[sheet_name]

            # Preserve text beginning with "=" as literal text.
            for row in worksheet.iter_rows():

                for cell in row:

                    if cell.data_type == "f":
                        cell.data_type = "s"

            format_worksheet(worksheet)

    return buffer.getvalue()


# SINGLE DATASET EXCEL EXPORT

def dataframe_to_excel(
    df,
    sheet_name="Dataset",
):

    return create_excel_workbook({
        sheet_name: df
    })


# GENERATE QUALITY REPORT

def generate_quality_export(df, schema=None):

    validation = validate_uploaded_dataset(
        df,
        schema,
    )

    metrics = calculate_quality_metrics(
        df,
        schema,
    )

    return {
        "application": "LabelForge AI",
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "quality_metrics": metrics,
        "validation": validation,
    }


# GENERATE DEMONSTRATION REPORTS

def generate_demo_reports():

    reference = load_export_dataset(
        "Reference Dataset"
    )

    adjudicated = load_export_dataset(
        "Adjudicated Dataset"
    )

    reviewer_a = load_export_dataset(
        "Simulated Reviewer A"
    )

    reviewer_b = load_export_dataset(
        "Simulated Reviewer B"
    )

    agreement = run_demo_analysis()

    evaluation = run_reference_demo()

    quality = generate_quality_export(
        adjudicated
    )

    summary = pd.DataFrame({
        "Metric": [
            "Application",
            "Dataset Type",
            "Reference Records",
            "Adjudicated Records",
            "Reviewer Agreement (%)",
            "Mean Reviewer Field Kappa",
            "Reviewer Disagreements",
            "Reference Agreement (%)",
            "Reference Mismatches",
            "Exact Record Agreement (%)",
            "Label Validity (%)",
            "Label Completeness (%)",
        ],
        "Value": [
            "LabelForge AI",
            "Synthetic demonstration",
            len(reference),
            len(adjudicated),
            agreement["summary"]["agreement_rate"],
            agreement["summary"]["mean_field_kappa"],
            agreement["summary"]["disagreements"],
            evaluation["summary"]["agreement_rate"],
            evaluation["summary"]["mismatched_labels"],
            evaluation["summary"]["exact_record_rate"],
            quality["quality_metrics"]["validity_rate"],
            quality["quality_metrics"]["completeness_rate"],
        ],
    })

    return {
        "summary": summary,
        "reference": reference,
        "adjudicated": adjudicated,
        "reviewer_a": reviewer_a,
        "reviewer_b": reviewer_b,
        "agreement": agreement,
        "evaluation": evaluation,
        "quality": quality,
    }


# COMPLETE EXCEL REPORT

def generate_project_workbook(reports):

    sheets = {
        "Executive Summary":
            reports["summary"],

        "Reference Dataset":
            reports["reference"],

        "Adjudicated Dataset":
            reports["adjudicated"],

        "Reviewer A":
            reports["reviewer_a"],

        "Reviewer B":
            reports["reviewer_b"],

        "Reviewer Agreement":
            reports["agreement"]["metrics"],

        "Reviewer Disagreements":
            reports["agreement"]["disagreements"],

        "Agreement Matrix":
            reports["agreement"]["confusion"],

        "Reference Evaluation":
            reports["evaluation"]["metrics"],

        "Reference Mismatches":
            reports["evaluation"]["disagreements"],

        "Reference Matrix":
            reports["evaluation"]["confusion"],
    }

    return create_excel_workbook(sheets)


# COMPLETE ZIP REPORT

def generate_project_archive(reports):

    buffer = BytesIO()

    workbook = generate_project_workbook(reports)

    with zipfile.ZipFile(
        buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        archive.writestr(
            "LabelForge_AI_Report.xlsx",
            workbook,
        )

        archive.writestr(
            "datasets/reference_dataset.csv",
            dataframe_to_csv(reports["reference"]),
        )

        archive.writestr(
            "datasets/adjudicated_dataset.csv",
            dataframe_to_csv(reports["adjudicated"]),
        )

        archive.writestr(
            "datasets/reviewer_a.csv",
            dataframe_to_csv(reports["reviewer_a"]),
        )

        archive.writestr(
            "datasets/reviewer_b.csv",
            dataframe_to_csv(reports["reviewer_b"]),
        )

        archive.writestr(
            "reports/quality_report.json",
            dictionary_to_json(reports["quality"]),
        )

        archive.writestr(
            "reports/reviewer_agreement.zip",
            reports["agreement"]["archive"],
        )

        archive.writestr(
            "reports/reference_evaluation.zip",
            reports["evaluation"]["archive"],
        )

        archive.writestr(
            "reports/executive_summary.csv",
            dataframe_to_csv(reports["summary"]),
        )

        archive.writestr(
            "README.txt",
            (
                "LabelForge AI - Demonstration Reports\n\n"
                "All bundled records are synthetic.\n"
                "Reviewer annotations are simulated.\n"
                "Reference agreement does not establish "
                "objective accuracy.\n"
                "The workbook contains 11 worksheets.\n"
                "The reports demonstrate annotation "
                "and quality assurance workflows.\n"
            ),
        )

    return buffer.getvalue()