
"""LabelForge AI — Annotation adjudication and final dataset export."""

import argparse
import csv
from pathlib import Path

if __package__:
    from .schema_config import DEFAULT_ALLOWED, load_schema
else:
    from schema_config import DEFAULT_ALLOWED, load_schema


SOURCE_COLUMNS = ["record_id", "text"]
LABEL_FIELDS = list(DEFAULT_ALLOWED)
ANNOTATION_COLUMNS = SOURCE_COLUMNS + LABEL_FIELDS

REVIEW_COLUMNS = [
    "record_id",
    "text",
    "field",
    "annotator_a_label",
    "annotator_b_label",
    "issue",
    "adjudication_status",
    "adjudicated_label",
    "adjudication_rationale",
]


def load_csv(path, columns, keys):
    records = {}

    with Path(path).open(
        encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file, strict=True)

        if sorted(reader.fieldnames or []) != sorted(columns):
            raise ValueError(f"Invalid columns in {path}")

        for row in reader:
            if None in row:
                raise ValueError(f"Extra columns in {path}")

            key = tuple(row[k] for k in keys)

            if any(not value or not value.strip() for value in key):
                raise ValueError(f"Missing identifier in {path}")

            if key in records:
                raise ValueError(f"Duplicate record: {key}")

            records[key] = row

    return records


def adjudicate(
    source,
    annotator_a,
    annotator_b,
    decisions,
    output,
    schema=None,
):
    allowed = load_schema(schema) if schema else DEFAULT_ALLOWED
    label_fields = list(allowed)
    annotation_columns = [*SOURCE_COLUMNS, *label_fields]

    records = load_csv(source, SOURCE_COLUMNS, ["record_id"])

    left = load_csv(
        annotator_a, annotation_columns, ["record_id"]
    )

    right = load_csv(
        annotator_b, annotation_columns, ["record_id"]
    )

    reviews = load_csv(
        decisions, REVIEW_COLUMNS, ["record_id", "field"]
    )

    if not records:
        raise ValueError("Source dataset is empty.")

    if records.keys() != left.keys() or records.keys() != right.keys():
        raise ValueError("Record IDs do not match across datasets.")

    final_rows = []
    resolved = 0
    pending = []

    for key, record in records.items():
        record_id = key[0]
        result = record.copy()

        if not (record["text"] or "").strip():
            raise ValueError(f"{record_id}: Empty source text.")

        if (
            left[key]["text"] != record["text"]
            or right[key]["text"] != record["text"]
        ):
            raise ValueError(f"{record_id}: Source text mismatch.")

        for field, valid_labels in allowed.items():
            label_a = left[key][field]
            label_b = right[key][field]

            if label_a not in valid_labels or label_b not in valid_labels:
                raise ValueError(
                    f"{record_id}: Invalid label for {field}"
                )

            if label_a == label_b:
                result[field] = label_a
                continue

            review = reviews.pop((record_id, field), None)

            if review is None:
                raise ValueError(
                    f"{record_id}: Missing review for {field}"
                )

            if (
                review["text"] != record["text"]
                or review["annotator_a_label"] != label_a
                or review["annotator_b_label"] != label_b
                or review["issue"] != "label_disagreement"
            ):
                raise ValueError(
                    f"{record_id}: Inconsistent review for {field}"
                )

            if review["adjudication_status"] == "pending":
                pending.append(f"{record_id} - {field}")
                continue

            if review["adjudication_status"] != "resolved":
                raise ValueError(
                    f"{record_id}: Invalid adjudication status."
                )

            final_label = review["adjudicated_label"]
            rationale = review["adjudication_rationale"]

            if final_label not in valid_labels:
                raise ValueError(
                    f"{record_id}: Invalid final label for {field}"
                )

            if not rationale or not rationale.strip():
                raise ValueError(
                    f"{record_id}: Missing adjudication rationale."
                )

            result[field] = final_label
            resolved += 1

        final_rows.append(result)

    if reviews:
        raise ValueError("Unexpected or outdated review records.")

    if pending:
        print("\nADJUDICATION INCOMPLETE")
        print(f"Pending decisions: {len(pending)}")

        for item in pending:
            print(f"  - {item}")

        print("\nExport blocked until all decisions are resolved.")
        return False

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=annotation_columns
        )
        writer.writeheader()
        writer.writerows(final_rows)

    print("\nADJUDICATION COMPLETE")
    print(f"Records exported: {len(final_rows)}")
    print(f"Disagreements resolved: {resolved}")
    print(f"Output: {output}")

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Validate adjudication and export final labels."
    )

    parser.add_argument(
        "--source", default="data/unlabeled_source.csv"
    )
    parser.add_argument(
        "--annotator-a", default="data/simulated_annotator_a.csv"
    )
    parser.add_argument(
        "--annotator-b", default="data/simulated_annotator_b.csv"
    )
    parser.add_argument(
        "--decisions",
        default="reports/independent_agreement/disagreements.csv",
    )
    parser.add_argument(
        "--output", default="data/adjudicated_dataset.csv"
    )

    parser.add_argument(
        "--schema",
        type=Path,
        default=None,
        help="Optional JSON annotation schema",
    )
    args = parser.parse_args()

    try:
        success = adjudicate(
            args.source,
            args.annotator_a,
            args.annotator_b,
            args.decisions,
            args.output,
            schema=args.schema,
        )
        return 0 if success else 1

    except (ValueError, OSError, csv.Error) as error:
        print(f"ERROR: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
