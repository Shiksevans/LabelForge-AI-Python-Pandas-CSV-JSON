"""LabelForge AI - Reviewer Agreement Analytics."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.agreement_utils import (
    run_demo_analysis,
    run_agreement_analysis,
    build_confusion_matrix,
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
NAVY = "#0F172A"
BLUE = "#2563EB"
RED = "#E11D48"
AMBER = "#F59E0B"


def render_agreement_page():

    # HEADER

    st.markdown(
        """
        <div class="hero">
            <div class="hero-tag">
                ANNOTATION QUALITY ANALYTICS
            </div>
            <div class="hero-title">
                Reviewer Agreement
            </div>
            <div class="hero-description">
                Compare independent annotation files,
                measure consistency and investigate
                reviewer disagreements.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ANALYSIS MODE

    mode = st.radio(
        "Analysis mode",
        [
            "Demonstration",
            "Expanded Demonstration",
            "Upload Reviewer Files",
        ],
        horizontal=True,
        key="agreement_mode",
    )

    result = None

    if mode == "Demonstration":

        st.info(
            "This demonstration uses 60 synthetic records "
            "and two simulated reviewers. Results demonstrate "
            "the software workflow, not real human reliability."
        )

        try:

            with st.spinner(
                "Calculating reviewer agreement..."
            ):
                result = run_demo_analysis()

        except Exception as error:
            st.error(f"Analysis failed: {error}")
            return

    elif mode == "Expanded Demonstration":

        st.info(
            "This demonstration uses 1,000 synthetic records "
            "and two simulated reviewers with deliberately "
            "introduced label differences. Results demonstrate "
            "the evaluation workflow and do not establish "
            "independent human reviewer reliability."
        )

        expanded_dir = ROOT / "data" / "expanded"

        try:

            with st.spinner(
                "Analyzing 1,000 records and 4,000 paired labels..."
            ):

                source = pd.read_csv(
                    expanded_dir / "unlabeled_source.csv",
                    dtype=str,
                    keep_default_na=False,
                    encoding="utf-8-sig",
                )

                reviewer_a = pd.read_csv(
                    expanded_dir / "reviewer_a.csv",
                    dtype=str,
                    keep_default_na=False,
                    encoding="utf-8-sig",
                )

                reviewer_b = pd.read_csv(
                    expanded_dir / "reviewer_b.csv",
                    dtype=str,
                    keep_default_na=False,
                    encoding="utf-8-sig",
                )

                result = run_agreement_analysis(
                    source,
                    reviewer_a,
                    reviewer_b,
                    schema=DEFAULT_ALLOWED,
                )

        except Exception as error:

            st.error(
                f"Expanded analysis failed: {error}"
            )
            return

    else:

        st.subheader("01 · Configure comparison")

        schema_option = st.selectbox(
            "Annotation schema",
            [
                "Customer Support",
                "LLM Response Evaluation",
                "Upload Custom JSON",
            ],
            key="agreement_schema",
        )

        schema = None

        if schema_option == "Customer Support":

            schema = DEFAULT_ALLOWED

        elif schema_option == "LLM Response Evaluation":

            try:
                schema = load_schema(
                    ROOT / "examples/custom_schema.json"
                )

            except (OSError, ValueError) as error:
                st.error(str(error))
                return

        else:

            schema_file = st.file_uploader(
                "Upload custom JSON schema",
                type=["json"],
                key="agreement_json",
            )

            if schema_file is not None:

                try:
                    schema = read_uploaded_schema(
                        schema_file.getvalue()
                    )

                except ValueError as error:
                    st.error(str(error))
                    return

        if schema is None:
            st.info("Upload a valid schema to continue.")
            return

        with st.expander("Required dataset structure"):

            st.markdown("**Source dataset**")

            st.code("record_id, text")

            st.markdown("**Reviewer datasets**")

            st.code(
                ", ".join(
                    ["record_id", "text", *schema.keys()]
                )
            )

            st.caption(
                "Both reviewers must annotate the same "
                "source records using matching record IDs "
                "and identical source text."
            )

        col1, col2, col3 = st.columns(3)

        with col1:

            with st.container(border=True):

                st.markdown("#### Source Dataset")

                source_file = st.file_uploader(
                    "Original messages",
                    type=["csv", "xlsx"],
                    key="agreement_source",
                )

        with col2:

            with st.container(border=True):

                st.markdown("#### Reviewer A")

                file_a = st.file_uploader(
                    "First annotation file",
                    type=["csv", "xlsx"],
                    key="agreement_reviewer_a",
                )

        with col3:

            with st.container(border=True):

                st.markdown("#### Reviewer B")

                file_b = st.file_uploader(
                    "Second annotation file",
                    type=["csv", "xlsx"],
                    key="agreement_reviewer_b",
                )

        if any(
            item is None
            for item in [source_file, file_a, file_b]
        ):
            st.info(
                "Upload all three files to begin comparison."
            )
            return

        try:

            with st.spinner(
                "Processing reviewer datasets..."
            ):

                source = read_uploaded_dataset(
                    source_file.name,
                    source_file.getvalue(),
                )

                reviewer_a = read_uploaded_dataset(
                    file_a.name,
                    file_a.getvalue(),
                )

                reviewer_b = read_uploaded_dataset(
                    file_b.name,
                    file_b.getvalue(),
                )

                source_columns = ["record_id", "text"]

                if not set(source_columns).issubset(
                    source.columns
                ):
                    st.error(
                        "Source dataset requires "
                        "record_id and text columns."
                    )
                    return

                source = source[source_columns].copy()

                result = run_agreement_analysis(
                    source,
                    reviewer_a,
                    reviewer_b,
                    schema=schema,
                )

        except Exception as error:

            st.error(
                f"Unable to complete comparison: {error}"
            )
            return

    # ANALYSIS RESULTS

    if result is None:
        return

    summary = result["summary"]
    metrics = result["metrics"].copy()
    confusion = result["confusion"]
    disagreements = result["disagreements"]
    issues = result["issues"]
    schema = result["schema"]

    st.divider()

    st.subheader("Agreement overview")

    if (
        summary["status"] == "COMPLETE"
        and summary["validation_issues"] == 0
    ):

        st.success(
            "Comparison complete. No validation issues detected."
        )

    else:

        st.warning(
            "Comparison incomplete or validation issues detected. "
            "Agreement scores include only valid paired labels."
        )

    # METRIC CARDS

    agreement = summary["agreement_rate"]
    kappa = summary["mean_field_kappa"]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Source Records",
        f"{summary['total_records']:,}",
    )

    col2.metric(
        "Overall Agreement",
        f"{agreement:.2f}%"
        if agreement is not None
        else "N/A",
    )

    col3.metric(
        "Mean Field Kappa",
        f"{kappa:.4f}"
        if kappa is not None
        else "N/A",
    )

    col4.metric(
        "Disagreements",
        f"{summary['disagreements']:,}",
    )

    st.markdown("")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Annotation Fields",
        summary["total_fields"],
    )

    col2.metric(
        "Paired Labels",
        f"{summary['total_pairs']:,}",
    )

    col3.metric(
        "Matching Labels",
        f"{summary['matching_labels']:,}",
    )

    col4.metric(
        "Validation Issues",
        summary["validation_issues"],
    )

    st.caption(
        "Overall agreement uses all valid paired annotations. "
        "Mean field kappa averages the defined field-level "
        "Cohen's kappa values."
    )

    # AGREEMENT CHARTS

    st.divider()

    st.subheader("Field-level performance")

    metrics["Display Field"] = (
        metrics["field"]
        .str.replace("_", " ")
        .str.title()
    )

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.markdown("#### Agreement percentage")

            fig = px.bar(
                metrics,
                x="percent_agreement",
                y="Display Field",
                orientation="h",
                text="percent_agreement",
                color_discrete_sequence=[TEAL],
            )

            fig.update_traces(
                texttemplate="%{x:.2f}%",
                textposition="inside",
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
                    r=20,
                    t=20,
                    b=20,
                ),
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

    with right:

        with st.container(border=True):

            st.markdown("#### Cohen's kappa")

            kappa_metrics = metrics.dropna(
                subset=["cohens_kappa"]
            )

            if not kappa_metrics.empty:

                fig = px.bar(
                    kappa_metrics,
                    x="cohens_kappa",
                    y="Display Field",
                    orientation="h",
                    text="cohens_kappa",
                    color_discrete_sequence=[BLUE],
                )

                fig.update_traces(
                    texttemplate="%{x:.3f}",
                    textposition="auto",
                )

                fig.update_layout(
                    height=380,
                    xaxis_range=[-1, 1],
                    xaxis_title="Cohen's kappa",
                    yaxis_title=None,
                    paper_bgcolor="white",
                    plot_bgcolor="white",
                    margin=dict(
                        l=10,
                        r=20,
                        t=20,
                        b=20,
                    ),
                )

                fig.add_vline(
                    x=0,
                    line_dash="dot",
                    line_color="#94A3B8",
                )

                st.plotly_chart(
                    fig,
                    width="stretch",
                )

            else:

                st.info(
                    "Kappa is undefined for these data."
                )

    with st.expander("Understanding the agreement metrics"):

        st.markdown(
            """
            **Percentage agreement**

            The proportion of valid paired labels
            on which both reviewers agree.

            **Cohen's kappa**

            A measure of agreement adjusted for
            agreement expected by chance.

            - **1.0** indicates perfect agreement
              when kappa is defined.
            - **0.0** indicates agreement at the
              expected chance level.
            - **Negative values** indicate agreement
              below the expected chance level.

            Small datasets and imbalanced label
            distributions can affect interpretation.

            Undefined kappa values are excluded
            from the mean field kappa.
            """
        )

    # DETAILED METRICS

    st.subheader("Detailed agreement metrics")

    display_metrics = metrics[
        [
            "field",
            "paired_valid_n",
            "matching_n",
            "disagreement_n",
            "percent_agreement",
            "cohens_kappa",
        ]
    ].copy()

    display_metrics.columns = [
        "Field",
        "Valid Pairs",
        "Matches",
        "Disagreements",
        "Agreement",
        "Kappa",
    ]

    st.dataframe(
        display_metrics,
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

    st.subheader("Interactive confusion matrix")

    selected_field = st.selectbox(
        "Select annotation field",
        list(schema.keys()),
        format_func=lambda value: (
            value.replace("_", " ").title()
        ),
        key="agreement_matrix_field",
    )

    matrix = build_confusion_matrix(
        confusion,
        selected_field,
        schema,
    )

    matrix_total = int(matrix.to_numpy().sum())

    diagonal = sum(
        int(matrix.loc[label, label])
        for label in matrix.index
    )

    off_diagonal = matrix_total - diagonal

    c1, c2, c3 = st.columns(3)

    c1.metric("Compared Labels", matrix_total)
    c2.metric("Agreements", diagonal)
    c3.metric("Disagreements", off_diagonal)

    if matrix_total > 0:

        fig = go.Figure(
            data=go.Heatmap(
                z=matrix.to_numpy(),
                x=list(matrix.columns),
                y=list(matrix.index),
                colorscale=[
                    [0, "#F0FDFA"],
                    [0.25, "#99F6E4"],
                    [0.50, "#2DD4BF"],
                    [0.75, "#0D9488"],
                    [1, "#134E4A"],
                ],
                text=matrix.to_numpy(),
                texttemplate="%{text}",
                textfont={"size": 15},
                hovertemplate=(
                    "Reviewer A: %{y}<br>"
                    "Reviewer B: %{x}<br>"
                    "Records: %{z}"
                    "<extra></extra>"
                ),
                colorbar=dict(title="Count"),
                xgap=3,
                ygap=3,
            )
        )

        fig.update_layout(
            height=max(430, len(matrix) * 55),
            xaxis_title="Reviewer B",
            yaxis_title="Reviewer A",
            paper_bgcolor="white",
            plot_bgcolor="white",
            margin=dict(
                l=20,
                r=20,
                t=30,
                b=20,
            ),
        )

        fig.update_yaxes(
            autorange="reversed"
        )

        st.plotly_chart(
            fig,
            width="stretch",
        )

        st.caption(
            "Diagonal cells represent matching labels. "
            "Off-diagonal cells represent disagreements."
        )

    else:

        st.info(
            "No valid paired labels for this field."
        )

    # DISAGREEMENT EXPLORER

    st.divider()

    st.subheader("Disagreement explorer")

    if disagreements.empty:

        if summary["total_pairs"] > 0:
            st.success(
                "No disagreements among valid paired labels."
            )
        else:
            st.warning(
                "No valid paired labels are available."
            )

    else:

        filter_field = st.selectbox(
            "Filter disagreement category",
            ["All fields"] + sorted(
                disagreements["field"].unique().tolist()
            ),
            key="agreement_filter",
        )

        filtered = disagreements.copy()

        if filter_field != "All fields":

            filtered = filtered[
                filtered["field"] == filter_field
            ]

        search = st.text_input(
            "Search disagreements",
            placeholder="Search record ID or message...",
            key="agreement_search",
        )

        if search:

            filtered = filtered[
                filtered["text"].str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False,
                )
                |
                filtered["record_id"].str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False,
                )
            ]

        st.caption(
            f"Displaying {len(filtered)} of "
            f"{len(disagreements)} disagreements."
        )

        st.dataframe(
            filtered[
                [
                    "record_id",
                    "text",
                    "field",
                    "annotator_a_label",
                    "annotator_b_label",
                    "adjudication_status",
                ]
            ],
            hide_index=True,
            width="stretch",
        )

        st.download_button(
            "Download filtered disagreements",
            data=filtered.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name=(
                "expanded_filtered_disagreements.csv"
                if mode == "Expanded Demonstration"
                else "uploaded_filtered_disagreements.csv"
                if mode == "Upload Reviewer Files"
                else "filtered_disagreements.csv"
            ),
            mime="text/csv",
        )

    # VALIDATION ISSUES

    st.divider()

    st.subheader("Validation diagnostics")

    if issues.empty:

        st.success(
            "No input validation issues detected."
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

    # DOWNLOAD CENTER

    st.divider()

    st.subheader("Export comparison reports")

    st.write(
        "Download the agreement metrics, confusion matrices, "
        "disagreements, validation results and summary."
    )

    st.download_button(
        "Download complete ZIP report",
        data=result["archive"],
        file_name=(
            "labelforge_expanded_agreement_reports.zip"
            if mode == "Expanded Demonstration"
            else "labelforge_uploaded_agreement_reports.zip"
            if mode == "Upload Reviewer Files"
            else "labelforge_agreement_reports.zip"
        ),
        mime="application/zip",
        type="primary",
    )

    st.caption(
        "Agreement measures reviewer consistency. "
        "High agreement alone does not establish "
        "annotation accuracy."
    )