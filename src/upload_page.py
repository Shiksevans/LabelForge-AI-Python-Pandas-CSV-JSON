"""LabelForge AI - Upload and Validation Center."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.schema_config import DEFAULT_ALLOWED, load_schema

from src.dashboard_utils import (
    read_uploaded_dataset,
    read_uploaded_schema,
    validate_uploaded_dataset,
    calculate_quality_metrics,
    export_quality_report,
)


ROOT = Path(__file__).resolve().parents[1]


def render_upload_page():

    st.markdown(
        """
        <div class="hero">
            <div class="hero-tag">
                DATA QUALITY WORKSPACE
            </div>
            <div class="hero-title">
                Upload & Validation
            </div>
            <div class="hero-description">
                Upload annotation datasets, identify
                quality issues and generate validation reports.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("01 · Configure your dataset")

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.markdown("#### Upload dataset")

            uploaded_file = st.file_uploader(
                "Select a CSV or Excel file",
                type=["csv", "xlsx"],
                key="dataset_upload",
            )

            st.caption(
                "Maximum 10 MB | 50,000 rows | 100 columns"
            )

            st.caption(
                "For Excel files, the first worksheet is used."
            )

    with right:

        with st.container(border=True):

            st.markdown("#### Annotation schema")

            schema_option = st.selectbox(
                "Select validation schema",
                [
                    "Customer Support",
                    "LLM Response Evaluation",
                    "Upload Custom JSON",
                ],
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

                uploaded_schema = st.file_uploader(
                    "Upload JSON schema",
                    type=["json"],
                    key="custom_json_schema",
                )

                if uploaded_schema is not None:

                    try:
                        schema = read_uploaded_schema(
                            uploaded_schema.getvalue()
                        )

                    except ValueError as error:
                        st.error(str(error))
                        return

            if schema:

                st.success(
                    f"Schema loaded: {len(schema)} fields"
                )

                with st.expander("View required columns"):

                    required = [
                        "record_id",
                        "text",
                        *schema.keys(),
                    ]

                    st.code(", ".join(required))

                with st.expander("View permitted labels"):

                    for field, labels in schema.items():

                        st.markdown(
                            f"**{field.replace('_', ' ').title()}**"
                        )

                        st.text(", ".join(sorted(labels)))

    if schema is None:

        st.info(
            "Upload a valid JSON schema to continue."
        )
        return

    # DOWNLOADABLE DATASET TEMPLATE

    template = pd.DataFrame(
        columns=[
            "record_id",
            "text",
            *schema.keys(),
        ]
    )

    st.download_button(
        "Download blank CSV template",
        data=template.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name="labelforge_template.csv",
        mime="text/csv",
    )

    if uploaded_file is None:

        st.info(
            "Upload a dataset to begin quality validation."
        )
        return

    # PROCESS UPLOADED DATA

    try:

        with st.spinner("Validating dataset..."):

            df = read_uploaded_dataset(
                uploaded_file.name,
                uploaded_file.getvalue(),
            )

            report = validate_uploaded_dataset(
                df,
                schema,
            )

            metrics = calculate_quality_metrics(
                df,
                schema,
            )

    except Exception as error:

        st.error(
            f"Unable to process dataset: {error}"
        )
        return

    st.divider()

    # VALIDATION RESULTS

    st.subheader("02 · Validation results")

    st.caption(
        f"Dataset: {uploaded_file.name}"
    )

    if report["status"] == "PASS":

        st.success(
            "VALIDATION PASSED — All structural checks passed."
        )

    else:

        st.error(
            "VALIDATION FAILED — Quality issues detected."
        )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Records",
        f"{metrics['total_records']:,}",
    )

    col2.metric(
        "Label Validity",
        f"{metrics['validity_rate']:.1f}%",
    )

    col3.metric(
        "Completeness",
        f"{metrics['completeness_rate']:.1f}%",
    )

    col4.metric(
        "Validation Issues",
        report["error_count"],
    )

    st.caption(
        "Validation issues count reported error entries. "
        "One entry may affect multiple records."
    )

    st.markdown("")

    # QUALITY ANALYTICS

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.markdown("#### Label quality distribution")

            quality_df = pd.DataFrame({
                "Category": [
                    "Valid",
                    "Invalid",
                    "Missing",
                ],
                "Count": [
                    metrics["valid_labels"],
                    metrics["invalid_labels"],
                    metrics["missing_labels"],
                ],
            })

            if metrics["total_labels"] > 0:

                fig = px.pie(
                    quality_df,
                    names="Category",
                    values="Count",
                    hole=0.65,
                    color="Category",
                    color_discrete_map={
                        "Valid": "#0D9488",
                        "Invalid": "#E11D48",
                        "Missing": "#F59E0B",
                    },
                )

                fig.update_layout(
                    height=340,
                    paper_bgcolor="white",
                    margin=dict(
                        l=15,
                        r=15,
                        t=20,
                        b=20,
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
                        f"<b>{metrics['validity_rate']:.1f}%</b>"
                        "<br>Valid"
                    ),
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                    font=dict(
                        size=20,
                        color="#0F172A",
                    ),
                )

                st.plotly_chart(
                    fig,
                    width="stretch",
                )

            else:
                st.warning("No annotation records available.")

    with right:

        with st.container(border=True):

            st.markdown("#### Quality summary")

            summary = pd.DataFrame({
                "Metric": [
                    "Total annotation labels",
                    "Valid labels",
                    "Invalid labels",
                    "Missing labels",
                    "Duplicate ID rows",
                    "Empty text rows",
                    "Annotation fields",
                    "Dataset columns",
                ],
                "Value": [
                    str(metrics["total_labels"]),
                    str(metrics["valid_labels"]),
                    str(metrics["invalid_labels"]),
                    str(metrics["missing_labels"]),
                    str(report.get(
                        "duplicate_id_rows",
                        "Not evaluated",
                    )),
                    str(report.get(
                        "empty_text_rows",
                        "Not evaluated",
                    )),
                    str(len(schema)),
                    str(len(df.columns)),
                ],
            })

            st.dataframe(
                summary,
                hide_index=True,
                width="stretch",
            )

    # FIELD-LEVEL ANALYSIS

    st.subheader("03 · Field-level quality")

    field_results = []

    for field, allowed in schema.items():

        if field in df.columns:

            values = df[field].fillna("").astype(str)

            blank = values.str.strip().eq("")
            valid = values.isin(allowed) & ~blank

            valid_count = int(valid.sum())
            missing_count = int(blank.sum())

            invalid_count = int(
                (~valid & ~blank).sum()
            )

        else:

            valid_count = 0
            missing_count = len(df)
            invalid_count = 0

        percentage = (
            round(valid_count / len(df) * 100, 2)
            if len(df)
            else 0
        )

        field_results.append({
            "Field": field,
            "Valid": valid_count,
            "Invalid": invalid_count,
            "Missing": missing_count,
            "Validity": percentage,
        })

    field_df = pd.DataFrame(field_results)

    st.dataframe(
        field_df,
        hide_index=True,
        width="stretch",
        column_config={
            "Validity": st.column_config.ProgressColumn(
                "Validity",
                min_value=0,
                max_value=100,
                format="%.1f%%",
            )
        },
    )

    # DETECTED ISSUES

    st.subheader("04 · Detected issues")

    if report["errors"]:

        for number, issue in enumerate(
            report["errors"],
            start=1,
        ):

            title = issue["type"].replace(
                "_", " "
            ).title()

            with st.expander(
                f"Issue {number} — {title}",
                expanded=True,
            ):
                st.json(issue)

    else:

        st.success(
            "No structural validation issues detected."
        )

    if report.get("missing_columns"):

        st.warning(
            "Some structural checks could not run because "
            "required columns are missing."
        )

    # DATA PREVIEW

    st.subheader("05 · Dataset preview")

    st.caption(
        "Showing up to the first 100 records."
    )

    st.dataframe(
        df.head(100),
        hide_index=True,
        width="stretch",
    )

    # EXPORT CENTER

    st.subheader("06 · Export results")

    full_report = {
        "filename": uploaded_file.name,
        "schema": schema_option,
        "quality_metrics": metrics,
        "validation_report": report,
        "field_quality": field_results,
    }

    col1, col2 = st.columns(2)

    with col1:

        st.download_button(
            "Download JSON quality report",
            data=export_quality_report(full_report),
            file_name="labelforge_quality_report.json",
            mime="application/json",
            type="primary",
        )

    with col2:

        st.download_button(
            "Download field quality CSV",
            data=field_df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="field_quality_report.csv",
            mime="text/csv",
        )

    st.caption(
        "Structural validation measures dataset consistency. "
        "It does not establish semantic annotation accuracy."
    )