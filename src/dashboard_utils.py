"""LabelForge AI dashboard dataset processing utilities."""

from __future__ import annotations

import csv
import json
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pandas as pd

from src.schema_config import (
    DEFAULT_ALLOWED,
    validate_schema,
)

from src.validate_dataset import validate_dataframe


MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_SCHEMA_SIZE = 512 * 1024
MAX_ROWS = 50000
MAX_COLUMNS = 100
MAX_EXCEL_EXPANDED_SIZE = 50 * 1024 * 1024

SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}


# DATASET FILE VALIDATION

def validate_upload(filename: str, content: bytes) -> str:

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Unsupported file format. Upload CSV or XLSX."
        )

    if not content:
        raise ValueError("The uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE:
        raise ValueError(
            "Dataset exceeds the 10 MB upload limit."
        )

    return extension


# COLUMN VALIDATION

def validate_headers(headers):

    if not headers:
        raise ValueError("Dataset has no columns.")

    if len(headers) > MAX_COLUMNS:
        raise ValueError(
            f"Maximum supported columns: {MAX_COLUMNS}."
        )

    if any(
        value is None or not str(value).strip()
        for value in headers
    ):
        raise ValueError(
            "Dataset contains unnamed columns."
        )

    names = [str(value) for value in headers]

    if len(names) != len(set(names)):
        raise ValueError(
            "Duplicate column names detected."
        )


# CSV AND EXCEL PROCESSING

def read_uploaded_dataset(
    filename: str,
    content: bytes,
) -> pd.DataFrame:

    extension = validate_upload(filename, content)

    if extension == ".csv":

        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(
                "CSV encoding must be UTF-8."
            ) from error

        try:
            reader = csv.reader(
                StringIO(text),
                strict=True,
            )

            headers = next(reader, None)

            validate_headers(headers)

            rows = []

            for row in reader:

                if not row:
                    continue

                if len(row) != len(headers):
                    raise ValueError(
                        f"Incorrect column count on "
                        f"CSV line {reader.line_num}."
                    )

                rows.append(row)

                if len(rows) > MAX_ROWS:
                    raise ValueError(
                        f"Maximum supported rows: {MAX_ROWS}."
                    )

            df = pd.DataFrame(
                rows,
                columns=headers,
                dtype=str,
            )

        except csv.Error as error:
            raise ValueError(
                f"Invalid CSV structure: {error}"
            ) from error

    else:

        try:
            with ZipFile(BytesIO(content)) as archive:

                expanded_size = sum(
                    item.file_size
                    for item in archive.infolist()
                )

                if expanded_size > MAX_EXCEL_EXPANDED_SIZE:
                    raise ValueError(
                        "Expanded Excel workbook is too large."
                    )

            raw = pd.read_excel(
                BytesIO(content),
                engine="openpyxl",
                header=None,
                dtype=str,
                keep_default_na=False,
                nrows=MAX_ROWS + 2,
            )

        except BadZipFile as error:
            raise ValueError(
                "Invalid or corrupted Excel workbook."
            ) from error

        except (KeyError, OSError) as error:
            raise ValueError(
                "Unable to read Excel workbook."
            ) from error

        if raw.empty:
            raise ValueError("Excel workbook is empty.")

        headers = raw.iloc[0].tolist()

        validate_headers(headers)

        df = raw.iloc[1:].copy()
        df.columns = headers
        df.reset_index(drop=True, inplace=True)

    if len(df) > MAX_ROWS:
        raise ValueError(
            f"Maximum supported rows: {MAX_ROWS}."
        )

    return df


# CUSTOM JSON SCHEMA

def read_uploaded_schema(content: bytes) -> dict:

    if not content:
        raise ValueError("Schema file is empty.")

    if len(content) > MAX_SCHEMA_SIZE:
        raise ValueError(
            "Schema exceeds the 512 KB limit."
        )

    try:
        schema = json.loads(
            content.decode("utf-8-sig")
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(
            "Invalid JSON schema file."
        ) from error

    return validate_schema(schema)


# DATA QUALITY VALIDATION

def validate_uploaded_dataset(
    df: pd.DataFrame,
    schema=None,
) -> dict:

    active_schema = (
        DEFAULT_ALLOWED
        if schema is None
        else schema
    )

    report = validate_dataframe(
        df,
        allowed=active_schema,
    )

    report.setdefault("errors", [])
    report.setdefault("warnings", [])
    report.setdefault("missing_columns", [])

    report.setdefault(
        "error_count",
        len(report["errors"]),
    )

    report["column_count"] = int(len(df.columns))
    report["annotation_fields"] = len(active_schema)

    report["allowed_label_count"] = sum(
        len(labels)
        for labels in active_schema.values()
    )

    report["note"] = (
        "Structural validation only. A passing result "
        "does not establish annotation accuracy."
    )

    return report


# DATASET QUALITY METRICS

def calculate_quality_metrics(
    df: pd.DataFrame,
    schema=None,
) -> dict:

    active_schema = (
        DEFAULT_ALLOWED
        if schema is None
        else schema
    )

    total_records = len(df)
    total_labels = total_records * len(active_schema)

    valid_labels = 0
    missing_labels = 0
    invalid_labels = 0

    for field, allowed_values in active_schema.items():

        if field not in df.columns:
            missing_labels += total_records
            continue

        values = df[field].fillna("").astype(str)

        blank = values.str.strip().eq("")
        valid = values.isin(allowed_values) & ~blank

        valid_labels += int(valid.sum())
        missing_labels += int(blank.sum())
        invalid_labels += int((~valid & ~blank).sum())

    validity_rate = (
        round(valid_labels / total_labels * 100, 2)
        if total_labels
        else 0.0
    )

    completeness_rate = (
        round(
            (total_labels - missing_labels)
            / total_labels * 100,
            2,
        )
        if total_labels
        else 0.0
    )

    return {
        "total_records": total_records,
        "total_labels": total_labels,
        "valid_labels": valid_labels,
        "missing_labels": missing_labels,
        "invalid_labels": invalid_labels,
        "validity_rate": validity_rate,
        "completeness_rate": completeness_rate,
    }


# DOWNLOADABLE JSON REPORT

def export_quality_report(report: dict) -> bytes:

    return json.dumps(
        report,
        indent=2,
        ensure_ascii=False,
    ).encode("utf-8")