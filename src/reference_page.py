"""LabelForge AI - Reference Evaluation Dashboard."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.expanded_reference import MODES, evaluate_expanded
from src.reference_utils import (
    run_reference_demo,
    run_reference_analysis,
    build_reference_matrix,
)

from src.dashboard_utils import (
    read_uploaded_dataset,
    read_uploaded_schema,
)

from src.schema_config import (
    DEFAULT_ALLOWED,
    load_schema,
)


ROOT = Path(__file__).resolve().parents[1]

TEAL = "#0D9488"
BLUE = "#2563EB"
RED = "#E11D48"
AMBER = "#F59E0B"
NAVY = "#0F172A"


def format_percent(value):

    if value is None:
        return "N/A"

    return f"{value:.2f}%"


def render_reference_page():

    # HEADER

    st.markdown(
        """
        <div class="hero">
            <div class="hero-tag">
                REFERENCE BENCHMARKING
            </div>
            <div class="hero-title">
                Reference Evaluation
            </div>
            <div class="hero-description">
                Evaluate annotation consistency against
                reference labels, investigate mismatches
                and export quality reports.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # EVALUATION MODE

    mode = st.selectbox(
        "Select evaluation mode",
        [
            "Completed Annotations",
            "Simulated Errors",
            "Incomplete Annotations",
            *MODES,
            "Upload Your Own Datasets",
        ],
        key="reference_mode",
    )

    prefix = mode.lower().replace(" ", "_") + "_" if mode in MODES else ""
    result = None

    try:

        if mode in MODES:
            st.info(MODES[mode])
            with st.spinner("Comparing 1,000 synthetic records..."):
                result = evaluate_expanded(mode)

        elif mode == "Completed Annotations":

            st.info(
                "Comparing adjudicated synthetic annotations "
                "against the original synthetic reference."
            )

            result = run_reference_demo()

        elif mode == "Simulated Errors":

            st.warning(
                "Controlled demonstration with 12 deliberately "
                "introduced label mismatches."
            )

            result = run_reference_demo(
                simulate_errors=True
            )

        elif mode == "Incomplete Annotations":

            st.info(
                "Demonstrating how missing annotation labels "
                "affect evaluation coverage."
            )

            result = run_reference_demo(
                incomplete_demo=True
            )

        else:

            schema_option = st.selectbox(
                "Annotation schema",
                [
                    "Customer Support",
                    "LLM Response Evaluation",
                    "Upload Custom JSON",
                ],
                key="reference_schema",
            )

            schema = None

            if schema_option == "Customer Support":

                schema = DEFAULT_ALLOWED

            elif schema_option == "LLM Response Evaluation":

                schema = load_schema(
                    ROOT / "examples/custom_schema.json"
                )

            else:

                schema_file = st.file_uploader(
                    "Upload JSON schema",
                    type=["json"],
                    key="reference_json",
                )

                if schema_file is not None:

                    schema = read_uploaded_schema(
                        schema_file.getvalue()
                    )

            if schema is None:
                st.info("Upload your JSON schema.")
                return

            with st.expander("Required dataset columns"):

                st.code(
                    ", ".join(
                        ["record_id", "text", *schema.keys()]
                    )
                )

                st.caption(
                    "Both datasets must contain matching "
                    "record IDs and source messages."
                )

            left, right = st.columns(2)

            with left:

                with st.container(border=True):

                    st.markdown("#### Completed Annotations")

                    annotation_file = st.file_uploader(
                        "Upload annotation dataset",
                        type=["csv", "xlsx"],
                        key="reference_annotations",
                    )

            with right:

                with st.container(border=True):

                    st.markdown("#### Reference Dataset")

                    reference_file = st.file_uploader(
                        "Upload reference labels",
                        type=["csv", "xlsx"],
                        key="reference_benchmark",
                    )

            if (
                annotation_file is None
                or reference_file is None
            ):

                st.info(
                    "Upload both datasets to begin evaluation."
                )
                return

            with st.spinner("Evaluating annotation quality..."):

                annotations = read_uploaded_dataset(
                    annotation_file.name,
                    annotation_file.getvalue(),
                )

                reference = read_uploaded_dataset(
                    reference_file.name,
                    reference_file.getvalue(),
                )

                result = run_reference_analysis(
                    annotations,
                    reference,
                    schema=schema,
                )

    except Exception as error:

        st.error(f"Evaluation failed: {error}")
        return

    if result is None:
        return

    summary = result["summary"]
    metrics = result["metrics"].copy()
    disagreements = result["disagreements"]
    confusion = result["confusion"]
    issues = result["issues"]
    schema = result["schema"]

    # EVALUATION OVERVIEW

    st.divider()

    st.subheader("Evaluation overview")

    if (
        summary["status"] == "COMPLETE"
        and summary["validation_issues"] == 0
    ):

        st.success(
            "Evaluation complete. All expected labels "
            "are structurally valid."
        )

    else:

        st.warning(
            "Incomplete evaluation. Review missing labels "
            "and validation issues before interpreting scores."
        )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Reference Records",
        summary["reference_records"],
    )

    c2.metric(
        "Label Agreement",
        format_percent(summary["agreement_rate"]),
    )

    c3.metric(
        "Exact Record Match",
        format_percent(summary["exact_record_rate"]),
    )

    c4.metric(
        "Coverage",
        format_percent(summary["coverage_rate"]),
    )

    st.markdown("")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Matching Labels",
        summary["matching_labels"],
    )

    c2.metric(
        "Mismatched Labels",
        summary["mismatched_labels"],
    )

    kappa = summary["mean_field_kappa"]

    c3.metric(
        "Mean Field Kappa",
        f"{kappa:.4f}" if kappa is not None else "N/A",
    )

    c4.metric(
        "Validation Issues",
        summary["validation_issues"],
    )

    st.caption(
        "Agreement is calculated using valid paired labels. "
        "Exact record agreement requires every field to match."
    )

    # QUALITY ANALYTICS

    st.divider()

    st.subheader("Performance analytics")

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.markdown("#### Label comparison")

            unpaired = max(
                summary["expected_labels"]
                - summary["compared_labels"],
                0,
            )

            chart_data = pd.DataFrame({
                "Category": [
                    "Matching",
                    "Mismatched",
                    "Not compared",
                ],
                "Count": [
                    summary["matching_labels"],
                    summary["mismatched_labels"],
                    unpaired,
                ],
            })

            chart_data = chart_data[
                chart_data["Count"] > 0
            ]

            if not chart_data.empty:

                fig = px.pie(
                    chart_data,
                    names="Category",
                    values="Count",
                    hole=0.68,
                    color="Category",
                    color_discrete_map={
                        "Matching": TEAL,
                        "Mismatched": RED,
                        "Not compared": AMBER,
                    },
                )

                fig.update_layout(
                    height=380,
                    paper_bgcolor="white",
                    margin=dict(
                        l=15,
                        r=15,
                        t=20,
                        b=30,
                    ),
                    legend=dict(
                        orientation="h",
                        x=0.5,
                        xanchor="center",
                        y=-0.1,
                    ),
                )

                fig.add_annotation(
                    text=(
                        f"<b>{summary['expected_labels']}</b>"
                        "<br>Expected labels"
                    ),
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                    font=dict(
                        size=17,
                        color=NAVY,
                    ),
                )

                st.plotly_chart(
                    fig,
                    width="stretch",
                )

    with right:

        with st.container(border=True):

            st.markdown("#### Field-level agreement")

            metrics["Display Field"] = (
                metrics["field"]
                .str.replace("_", " ")
                .str.title()
            )

            valid_metrics = metrics[
                metrics["paired_valid_n"] > 0
            ]

            if not valid_metrics.empty:

                fig = px.bar(
                    valid_metrics,
                    x="exact_agreement_percent",
                    y="Display Field",
                    orientation="h",
                    text="exact_agreement_percent",
                    color_discrete_sequence=[BLUE],
                )

                fig.update_traces(
                    texttemplate="%{x:.2f}%",
                    textposition="auto",
                )

                fig.update_layout(
                    height=380,
                    xaxis_range=[0, 100],
                    xaxis_title="Agreement (%)",
                    yaxis_title=None,
                    paper_bgcolor="white",
                    plot_bgcolor="white",
                    margin=dict(
                        l=10,
                        r=25,
                        t=20,
                        b=20,
                    ),
                )

                st.plotly_chart(
                    fig,
                    width="stretch",
                )

            else:

                st.info(
                    "No valid paired labels available."
                )

    # DETAILED FIELD METRICS

    st.subheader("Detailed evaluation metrics")

    table = metrics[
        [
            "field",
            "source_reference_rows",
            "paired_valid_n",
            "matches",
            "disagreements",
            "exact_agreement_percent",
            "cohens_kappa_vs_reference",
        ]
    ].copy()

    table.columns = [
        "Field",
        "Reference Rows",
        "Valid Pairs",
        "Matches",
        "Mismatches",
        "Agreement",
        "Kappa",
    ]

    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "Agreement": st.column_config.ProgressColumn(
                "Agreement",
                min_value=0,
                max_value=100,
                format="%.2f%%",
            ),
            "Kappa": st.column_config.NumberColumn(
                "Kappa",
                format="%.4f",
            ),
        },
    )

    # CONFUSION MATRIX

    st.divider()

    st.subheader("Reference confusion matrix")

    selected_field = st.selectbox(
        "Choose annotation field",
        list(schema.keys()),
        format_func=lambda field: (
            field.replace("_", " ").title()
        ),
        key="reference_matrix_field",
    )

    matrix = build_reference_matrix(
        confusion,
        selected_field,
        schema,
    )

    total = int(matrix.to_numpy().sum())

    matched = sum(
        int(matrix.loc[label, label])
        for label in matrix.index
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Compared Labels", total)
    c2.metric("Matching Labels", matched)
    c3.metric("Mismatches", total - matched)

    if total > 0:

        fig = go.Figure(
            data=go.Heatmap(
                z=matrix.to_numpy(),
                x=list(matrix.columns),
                y=list(matrix.index),
                colorscale=[
                    [0, "#EFF6FF"],
                    [0.25, "#BFDBFE"],
                    [0.50, "#60A5FA"],
                    [0.75, "#2563EB"],
                    [1, "#1E3A8A"],
                ],
                text=matrix.to_numpy(),
                texttemplate="%{text}",
                textfont={"size": 15},
                hovertemplate=(
                    "Annotation: %{y}<br>"
                    "Reference: %{x}<br>"
                    "Count: %{z}"
                    "<extra></extra>"
                ),
                xgap=3,
                ygap=3,
                colorbar=dict(title="Count"),
            )
        )

        fig.update_layout(
            height=max(430, len(matrix) * 55),
            xaxis_title="Reference Label",
            yaxis_title="Annotation Label",
            paper_bgcolor="white",
            plot_bgcolor="white",
        )

        fig.update_yaxes(autorange="reversed")

        st.plotly_chart(
            fig,
            width="stretch",
        )

        st.caption(
            "Diagonal cells show matching annotations. "
            "Off-diagonal cells show discrepancies."
        )

    else:

        st.info(
            "No comparable labels for this field."
        )

    # MISMATCH EXPLORER

    st.divider()

    st.subheader("Mismatch explorer")

    if disagreements.empty:

        if summary["compared_labels"] > 0:

            st.success(
                "All comparable labels match the reference."
            )

        else:

            st.warning(
                "No labels were available for comparison."
            )

    else:

        selected_category = st.selectbox(
            "Filter mismatches by field",
            ["All fields"] + sorted(
                disagreements["field"].unique().tolist()
            ),
            key="reference_filter",
        )

        search = st.text_input(
            "Search record ID or message",
            placeholder="Enter a keyword...",
            key="reference_search",
        )

        filtered = disagreements.copy()

        if selected_category != "All fields":

            filtered = filtered[
                filtered["field"] == selected_category
            ]

        if search:

            filtered = filtered[
                filtered["record_id"].str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False,
                )
                |
                filtered["text"].str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False,
                )
            ]

        st.caption(
            f"Displaying {len(filtered)} of "
            f"{len(disagreements)} mismatches."
        )

        st.dataframe(
            filtered[
                [
                    "record_id",
                    "text",
                    "field",
                    "annotation_label",
                    "reference_label",
                    "adjudication_status",
                ]
            ],
            hide_index=True,
            width="stretch",
        )

        st.download_button(
            "Download filtered mismatches",
            data=filtered.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name=prefix + "reference_mismatches.csv",
            mime="text/csv",
        )

    # VALIDATION DIAGNOSTICS

    st.divider()

    st.subheader("Validation diagnostics")

    if issues.empty:

        st.success(
            "No structural validation issues detected."
        )

    else:

        st.error(
            f"{len(issues)} validation issues detected."
        )

        st.dataframe(
            issues,
            hide_index=True,
            width="stretch",
        )

    # EXPORT CENTER

    st.divider()

    st.subheader("Export evaluation reports")

    st.download_button(
        "Download complete evaluation ZIP",
        data=result["archive"],
        file_name=prefix + "labelforge_reference_evaluation.zip",
        mime="application/zip",
        type="primary",
    )

    st.caption(
        "Reference agreement depends on the quality of "
        "the selected reference labels. These results "
        "do not independently establish objective correctness."
    )