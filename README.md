![LabelForge AI — Annotation Intelligence Lab](docs/labelforge/banner.svg)

[![Open LabelForge AI](https://img.shields.io/badge/Live%20Demo-Open%20LabelForge-00766D)](https://labelforge-ai.streamlit.app/)
![Python 3.12](https://img.shields.io/badge/Python-3.12-143653)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-00766D)
![pandas and Plotly](https://img.shields.io/badge/Analysis-pandas%20%2B%20Plotly-143653)
[![LabelForge CI](https://github.com/Shiksevans/LabelForge-AI-Python-Pandas-CSV-JSON/actions/workflows/tests.yml/badge.svg?branch=master)](https://github.com/Shiksevans/LabelForge-AI-Python-Pandas-CSV-JSON/actions/workflows/tests.yml)

LabelForge AI helps reviewers find and resolve inconsistent labels in customer-support messages. It checks CSV and Excel files against an annotation schema, compares two reviewers, and records the reasoning behind each final decision.

**Can reviewers agree and still differ from the reference?** In the 60-message example, the simulated reviewers agree on 234 of 240 labels. After adjudication, 134 labels match the authored reference. The dashboard lets you trace those two results back to individual messages.

[Quick start](#quick-start) · [Screenshots](#screenshots) · [Methods and architecture](docs/labelforge/methods.md) · [Annotation handbook](guidelines/annotation_handbook.md)

**[Try the live demo](https://labelforge-ai.streamlit.app/)** · Open **Reviewer Agreement**, then choose **Expanded Demonstration**. The two simulated reviewers agree on 3,700 of 4,000 labels (92.50%). Open **Adjudication Workspace** and start the expanded demonstration to inspect the 300 differences. No upload is required.

## Quick start

Use Python 3.12. The commands below run from Windows PowerShell and select the virtual environment explicitly.

```powershell
git clone --branch master https://github.com/Shiksevans/LabelForge-AI-Python-Pandas-CSV-JSON.git
cd LabelForge-AI-Python-Pandas-CSV-JSON
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe -m streamlit run app.py
```

On macOS or Linux, run these commands from the cloned repository.

```bash
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements.txt
.venv312/bin/python -m streamlit run app.py
```

Open the **Local URL** printed by Streamlit. Both demonstrations ship with the repository.

## Try a review

1. In **Reviewer Agreement**, select **Demonstration**. Inspect the intent confusion matrix. One message has different intent labels.
2. Open **Adjudication Workspace** with the original demonstration. Find `LF012`. The customer asks for help changing two-factor authentication settings. Reviewer A chose product feedback and Reviewer B chose technical support.
3. Use the [handbook](guidelines/annotation_handbook.md) to decide whether account access fits better. Select a label, enter a rationale and save. The queue should now show five pending decisions.
4. Download a workspace backup before refreshing. Resolve all remaining disagreements to unlock the final dataset export.
5. To explore a larger queue, open **Workspace settings** and start **Expanded Demonstration**. Starting a new workspace replaces the current session.

## Screenshots

**Reviewer Agreement** shows how six differences affect the original demonstration.

![Agreement overview with 60 messages, 234 matching labels and six disagreements](docs/labelforge/agreement.webp)

**Adjudication Workspace** lets a reviewer filter by status, field or keyword and examine both proposed labels.

![Review queue showing the six pending decisions, including LF012](docs/labelforge/queue.webp)

## Choose a tool

| Page | Use it to |
|---|---|
| Overview | Inspect label validity, review routing and distribution charts. |
| Dataset Explorer | Search messages, filter annotations and export selected records. |
| Schema Manager | Inspect field definitions and permitted labels. |
| Upload & Validation | Check CSV or XLSX input and locate missing or invalid labels. |
| Reviewer Agreement | Compare two annotation files with a shared source and explore confusion matrices. |
| Reference Evaluation | Compare annotations against a benchmark and inspect coverage and mismatches. |
| Adjudication Workspace | Resolve disagreements, reopen decisions and restore saved work. |
| Export Center | Download bundled reports or export decisions from an active session. |

The sidebar dataset selector controls Overview and Dataset Explorer. Other pages have their own input controls.

## Read the results

| Synthetic demonstration | Original | Expanded |
|---|---:|---:|
| Messages | 60 | 1,000 |
| Paired labels | 240 | 4,000 |
| Reviewer disagreements | 6 | 300 |
| Reviewer agreement | 97.50% | 92.50% |
| Mean field Cohen’s κ | 0.9052 | 0.8790 |
| Bundled adjudicated labels matching reference | 55.83% | 100.00% |

**The expanded generator deliberately restores the reference labels during simulated adjudication.** Its 100% result checks that workflow. The figures above describe synthetic examples and cannot establish human reliability, model accuracy or production impact.

See [how the benchmarks were constructed](docs/labelforge/methods.md) and the [expanded dataset summary](data/expanded/dataset_summary.json).

## Validate your own data

The default CSV header is

```csv
record_id,text,intent,sentiment,urgency,review_required
```

Use one unique ID per message. Keep the same ID and source text in both reviewer files. For another taxonomy, supply a [JSON schema](examples/custom_schema.json) mapping each field to a nonempty list of distinct labels. The metadata names `record_id` and `text` are reserved.

Try the command-line validator from the repository root. The report goes to the system temporary folder so that the checked-in reports stay unchanged.

```powershell
.\.venv312\Scripts\python.exe src/validate_dataset.py --input data/expanded/reference_dataset.csv --report "$env:TEMP\LabelForge-quality.json"
```

Workspace backups contain readable message text, decisions and history. Store them privately and restore only trusted backups. Use synthetic or authorized data for demonstrations.

## Run the tests

```powershell
.\.venv312\Scripts\python.exe -m unittest discover -s tests -v
```

At commit `3f5cd59`, all 203 tests passed locally on Python 3.12. Combined statement and branch coverage was 84%. GitHub Actions runs the suite on Ubuntu for pushes and pull requests to `master`, enforces an 80% coverage threshold and retains the HTML report for 14 days. The suite exercises schema validation, agreement calculations, dashboard interactions, session recovery and export protection. Some tests intentionally trigger blocked exports. Check the final unittest result.

Developed by **Evans Shikutwa** · [Project summary](examples/portfolio_listing.md)
