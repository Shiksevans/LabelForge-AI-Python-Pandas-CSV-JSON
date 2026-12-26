# How LabelForge evaluates annotations

[Return to the dashboard guide](../../README.md)

## Architecture

```mermaid
flowchart TD
    A[Bundled examples or uploaded files] --> B[Select schema and validate records]
    B --> C[Compare two reviewers]
    B --> D[Compare annotations with reference]
    C --> E[Review disagreements and save rationales]
    E --> F{All decisions resolved?}
    F -->|No| E
    F -->|Yes| G[Final dataset]
    E <--> H[JSON workspace backup]
    C --> I[Agreement report]
    D --> J[Reference report]
```

[app.py](../../app.py) routes the dashboard pages. The [schema loader](../../src/schema_config.py) defines the default vocabulary. The [validator](../../src/validate_dataset.py) checks IDs, text, required columns and label membership. A valid label can still be the wrong choice for a message.

The [reviewer comparison](../../src/compare_annotations.py) and [reference comparison](../../src/compare_to_reference.py) answer different questions. Both use valid pairs with matching source text. The [adjudication engine](../../src/adjudicate.py) checks decisions and rationales before producing the final file. [Session recovery](../../src/session_utils.py) rebuilds a workspace and replays its history. The [export utilities](../../src/export_utils.py) assemble formatted workbooks and ZIP packages.

## Two examples of disagreement

In the original demonstration, 59 of 60 intent labels agree. Two reviewers can still choose the same incorrect category. For example, check how the handbook treats a request to change authentication settings before accepting a proposed label.

For the adjudicated original sample, 134 of 240 field values match the reference. Only 16 of 60 messages match in every field. One mismatched field is enough to prevent an exact record match.

| Input | What it represents |
|---|---|
| [Original reference](../../data/annotation_dataset.csv) | Authored labels for 60 synthetic messages |
| [Blank batch](../../data/unlabeled_batch.csv) | Incomplete example with 240 unfilled labels |
| [Original adjudicated file](../../data/adjudicated_dataset.csv) | Completed original example for reference comparison |
| [Expanded source](../../data/expanded/unlabeled_source.csv) | 1,000 synthetic messages and their IDs |
| [Expanded decision log](../../data/expanded/adjudication_log.csv) | 300 simulated resolutions with fixed example dates |

## Calculations

- **Paired agreement** divides matching labels by all valid compared labels. This weights fields by their number of valid pairs.
- **Coverage** divides compared labels by expected labels. With no comparable labels, coverage is zero and label agreement is unavailable.
- **Exact record agreement** counts records matching every required field relative to the reference record count.
- **Cohen’s κ** is calculated separately for each field as `(observed agreement − expected agreement) / (1 − expected agreement)`. Expected agreement uses the two label distributions. A field with expected agreement of one has undefined κ. The dashboard averages the defined field values equally.

Always inspect class counts. In the original example, urgency and review routing each have 58 matches, yet their κ values differ because the category distributions differ.

## Reproduce the expanded example

The [generator](../../src/generate_expanded_dataset.py) uses seed 6901 and handbook version 1.0. From the project root, run

```powershell
.\.venv312\Scripts\python.exe src/generate_expanded_dataset.py
```

It samples template variations for 240 billing, 220 technical support, 200 account access, 190 shipping and 150 product feedback records. It changes one label in each of 300 distinct records, with 75 disagreements per field. Reviewer A differs from the reference on 152 labels and Reviewer B on 148. The bundled adjudication reverses those changes.

The generator refuses to replace modified output files. Use a separate checkout for experiments. Repeated template structures limit linguistic diversity even when exact messages are unique. For human reliability research, obtain separate annotation passes and independently reviewed reference labels.

## What to check before sharing a report

1. Verify which collection or active workspace produced the file.
2. Check coverage and validation issues before interpreting agreement.
3. Inspect disagreement rows and the reasoning behind resolved cases.
4. Confirm that exported records and backup files are appropriate for the recipient.

The expanded workbook includes 13 worksheets. Its simulated decision log describes the bundled example. Use **Active Workspace** for the decisions made in your own session.
