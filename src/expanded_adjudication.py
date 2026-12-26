"""Expanded adjudication uses only source messages and simulated reviewers."""
from pathlib import Path
import pandas as pd
from src.adjudication_utils import create_workspace

DATA = Path(__file__).resolve().parents[1] / "data" / "expanded"
NAME = "Expanded Demonstration"


def create_expanded_workspace():
    frames = [
        pd.read_csv(DATA / filename, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        for filename in ("unlabeled_source.csv", "reviewer_a.csv", "reviewer_b.csv")
    ]
    return create_workspace(*frames)


def queue_page(rows, page, size):
    """Return a bounded, one-based page and retain original decision indexes."""
    if size < 1:
        raise ValueError("Page size must be positive.")
    pages = max(1, (len(rows) + size - 1) // size)
    current = max(1, min(page, pages))
    start = (current - 1) * size
    return rows.iloc[start:start + size], current, pages
