# LabelForge AI | Annotation quality assurance

**Evans Shikutwa** · Python, pandas, Streamlit, Plotly and openpyxl

[Project and screenshots](../README.md) · [Evaluation methods](../docs/labelforge/methods.md)

## Portfolio description

I built LabelForge AI to investigate where reviewers disagree on customer-support messages and record how those differences are resolved. The eight-page Streamlit application validates configurable schemas, calculates field-level Cohen’s kappa, visualizes confusion matrices and supports decisions with written rationales.

I designed a 60-message demonstration and a reproducible 1,000-message synthetic benchmark. The expanded example introduces 300 controlled disagreements across 4,000 paired labels. Reviewers can filter the queue, save and restore a session, and export a final dataset once every decision is resolved.

## CV bullets

- Built a Python and pandas workflow for validating CSV and Excel annotations against configurable JSON schemas.
- Implemented reviewer comparison, reference evaluation and interactive adjudication with history replay and protected exports.
- Verified the application with 171 passing local tests at commit `504494d`, including dashboard interactions and workbook integrity checks.

## Interview example

The original simulated reviewers agree on 97.50% of labels, yet the adjudicated dataset matches the authored reference on 55.83%. I use this example to explain why a team should inspect individual disagreements and reference quality before drawing conclusions from reviewer consistency.
