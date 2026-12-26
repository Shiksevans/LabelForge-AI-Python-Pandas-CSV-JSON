"""Expanded synthetic comparison modes for the reference dashboard."""
from random import Random

import pandas as pd

from src.reference_utils import DATA_DIR, DEFAULT_ALLOWED, run_reference_analysis

FILES = {
    "Expanded Reviewer A": "reviewer_a.csv",
    "Expanded Reviewer B": "reviewer_b.csv",
    "Expanded Adjudicated Dataset": "adjudicated_dataset.csv",
}
SIM = "Expanded Simulated Errors"
BLANK = "Expanded Incomplete Annotations"
MODES = {
    "Expanded Reviewer A": "Synthetic Reviewer A compared with the expanded reference.",
    "Expanded Reviewer B": "Synthetic Reviewer B compared with the expanded reference.",
    "Expanded Adjudicated Dataset": (
        "The generator restores reference labels during simulated adjudication. "
        "Perfect agreement is expected by construction."
    ),
    SIM: "One label changed in each of 200 distinct records, with 50 changes per field.",
    BLANK: "All 4,000 labels are intentionally blank. Agreement is unavailable.",
}


def read_expanded(name):
    return pd.read_csv(DATA_DIR / "expanded" / name, dtype=str,
                       keep_default_na=False, encoding="utf-8-sig")


def evaluate_expanded(mode):
    if mode not in MODES:
        raise ValueError(f"Unknown expanded mode: {mode}")
    reference = read_expanded("reference_dataset.csv")
    if len(reference) != 1000:
        raise ValueError("Expected the 1,000-record expanded reference.")
    if mode in FILES:
        annotations = read_expanded(FILES[mode])
    elif mode == BLANK:
        annotations = read_expanded("unlabeled_source.csv")
        for field in DEFAULT_ALLOWED:
            annotations[field] = ""
    else:
        annotations = reference.copy(deep=True)
        rng = Random(1201)
        fields = list(DEFAULT_ALLOWED)
        for n, row in enumerate(rng.sample(range(len(reference)), 200)):
            field = fields[n % len(fields)]
            choices = sorted(DEFAULT_ALLOWED[field] - {reference.at[row, field]})
            annotations.at[row, field] = rng.choice(choices)
    return run_reference_analysis(
        annotations, reference, scenario=f"{mode} | {MODES[mode]}"
    )
