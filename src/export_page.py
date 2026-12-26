"""LabelForge AI - Centralized Export Center."""

import pandas as pd
import streamlit as st

from src.export_utils import (
    DATASETS, EXPANDED,
    load_export_dataset,
    dataframe_to_csv,
    dataframe_to_excel,
    dictionary_to_json,
    generate_demo_reports,
    generate_project_workbook,
    generate_project_archive,
)

from src.adjudication_utils import (
    calculate_progress,
    export_decisions,
    export_history,
    generate_final_dataset,
)


EXCEL_MIME = (
    "application/vnd.openxmlformats-officedocument."
    "spreadsheetml.sheet"
)


def render_export_page():

    # HEADER

    st.markdown(
        """
        <div class="hero">
            <div class="hero-tag">
                REPORTING & DATA DELIVERY
            </div>
            <div class="hero-title">
                Export Center
            </div>
            <div class="hero-description">
                Download annotation datasets, evaluation reports,
                quality summaries and finalized review decisions.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    collection = st.selectbox(
        "Report collection", ["Original (60 records)", "Expanded (1,000 records)"],
        key="export_collection",
    )
    expanded = collection.startswith("Expanded")
    st.caption("The collection applies to bundled reports. Active Workspace uses your current review session.")
    if expanded:
        st.info("These simulated decisions restore the reference labels by design. "
                "Reviewer agreement measures the differences before resolution.")

    try:

        with st.spinner("Preparing demonstration reports..."):

            reports = generate_demo_reports(expanded=expanded)

    except Exception as error:

        st.error(
            f"Unable to prepare reports: {error}"
        )
        return

    # EXECUTIVE SUMMARY

    st.subheader("Export overview")

    st.caption(
        "The overview summarizes the bundled synthetic "
        "demonstration datasets."
    )

    agreement = reports["agreement"]["summary"]

    evaluation = reports["evaluation"]["summary"]

    quality = reports["quality"]["quality_metrics"]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Available Datasets",
        len(EXPANDED if expanded else DATASETS),
    )

    col2.metric(
        "Reviewer Agreement",
        f"{agreement['agreement_rate']:.2f}%",
    )

    col3.metric(
        "Reference Agreement",
        f"{evaluation['agreement_rate']:.2f}%",
    )

    col4.metric(
        "Label Validity",
        f"{quality['validity_rate']:.2f}%",
    )

    st.markdown("")

    # EXPORT NAVIGATION

    section = st.radio(
        "Export category",
        [
            "Complete Reports",
            "Individual Datasets",
            "Evaluation Reports",
            "Active Workspace",
        ],
        horizontal=True,
        key="export_category",
    )

    st.divider()

    # COMPLETE REPORTS

    if section == "Complete Reports":

        render_complete_reports(reports)

    elif section == "Individual Datasets":

        render_dataset_exports(expanded)

    elif section == "Evaluation Reports":

        render_evaluation_exports(reports)

    elif section == "Active Workspace":

        render_workspace_exports()

    st.divider()

    st.caption(
        "LabelForge AI | Reporting and Data Delivery"
    )


# COMPLETE PROJECT REPORTS

def render_complete_reports(reports):
    expanded = "decisions" in reports
    prefix = "expanded_" if expanded else ""
    sheet_count = 13 if expanded else 11
    file_count = 13 if expanded else 10
    if expanded:
        st.caption("Includes the unlabeled source and all 300 simulated decisions.")

    st.subheader("Complete demonstration reports")

    st.info(
        "These reports contain the bundled synthetic "
        "datasets and simulated reviewer results."
    )

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.markdown("### Excel Workbook")

            st.write(
                "A professionally formatted workbook "
                f"containing {sheet_count} organized worksheets."
            )

            st.markdown(
                """
                - Executive summary
                - Reference dataset
                - Adjudicated dataset
                - Reviewer A and B datasets
                - Agreement metrics
                - Confusion matrices
                - Reference mismatches
                """
            )

            excel = generate_project_workbook(reports)

            st.caption(
                f"{sheet_count} worksheets | {len(excel) / 1024:.1f} KB"
            )

            st.download_button(
                "Download Excel Workbook",
                data=excel,
                file_name=prefix + "LabelForge_AI_Report.xlsx",
                mime=EXCEL_MIME,
                type="primary",
                key="complete_excel",
            )

    with right:

        with st.container(border=True):

            st.markdown("### Complete ZIP Archive")

            st.write(
                "A consolidated package containing "
                "datasets and analytical reports."
            )

            st.markdown(
                """
                - Complete Excel workbook
                - Original CSV datasets
                - Adjudicated annotations
                - Reviewer comparison archive
                - Reference evaluation archive
                - JSON quality report
                - Executive summary and README
                """
            )

            archive = generate_project_archive(reports, workbook=excel)

            st.caption(
                f"{file_count} files | {len(archive) / 1024:.1f} KB"
            )

            st.download_button(
                "Download Complete ZIP",
                data=archive,
                file_name=prefix + "LabelForge_AI_Complete.zip",
                mime="application/zip",
                type="primary",
                key="complete_zip",
            )

    st.divider()

    st.subheader("Executive summary")

    summary = reports["summary"].copy()

    summary["Value"] = summary["Value"].astype(str)

    st.dataframe(
        summary,
        hide_index=True,
        width="stretch",
    )

    st.download_button(
        "Download Executive Summary CSV",
        data=dataframe_to_csv(summary),
        file_name=prefix + "executive_summary.csv",
        mime="text/csv",
        key="executive_summary_csv",
    )


# INDIVIDUAL DATASET EXPORTS

def render_dataset_exports(expanded=False):
    prefix = "expanded_" if expanded else ""

    st.subheader("Individual dataset downloads")

    selected = st.selectbox(
        "Choose dataset",
        list(EXPANDED if expanded else DATASETS),
        key=prefix + "individual_export_dataset",
    )

    try:

        df = load_export_dataset(selected, expanded=expanded)

    except Exception as error:

        st.error(str(error))
        return

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Records",
        len(df),
    )

    col2.metric(
        "Columns",
        len(df.columns),
    )

    col3.metric(
        "Export Formats",
        3,
    )

    st.markdown("")

    st.markdown("#### Dataset preview")

    st.dataframe(
        df.head(20),
        hide_index=True,
        width="stretch",
    )

    st.caption(
        "Preview shows up to 20 records. "
        "Downloads include the complete dataset."
    )

    filename = (
        prefix + selected.lower()
        .replace(" ", "_")
    )

    left, right = st.columns(2)

    with left:

        st.download_button(
            "Download CSV",
            data=dataframe_to_csv(df),
            file_name=f"{filename}.csv",
            mime="text/csv",
            type="primary",
            key="individual_csv",
        )

    with right:

        st.download_button(
            "Download Excel",
            data=dataframe_to_excel(df),
            file_name=f"{filename}.xlsx",
            mime=EXCEL_MIME,
            type="primary",
            key="individual_excel",
        )


    st.download_button(
        "Download JSON", data=dictionary_to_json(df.to_dict(orient="records")),
        file_name=f"{filename}.json", mime="application/json", key="individual_json",
    )


# EVALUATION REPORT DOWNLOADS

def render_evaluation_exports(reports):
    prefix = "expanded_" if "decisions" in reports else ""

    st.subheader("Evaluation and quality reports")

    st.caption(
        "Reports in this section use the bundled "
        "demonstration datasets."
    )

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.markdown("### Reviewer Agreement")

            agreement = reports["agreement"]

            summary = agreement["summary"]

            st.metric(
                "Overall Agreement",
                f"{summary['agreement_rate']:.2f}%",
            )

            st.write(
                f"Matching labels: "
                f"{summary['matching_labels']}"
            )

            st.write(
                f"Disagreements: "
                f"{summary['disagreements']}"
            )

            st.write(
                f"Mean field kappa: "
                f"{summary['mean_field_kappa']:.4f}"
            )

            st.download_button(
                "Download Agreement ZIP",
                data=agreement["archive"],
                file_name=prefix + "reviewer_agreement.zip",
                mime="application/zip",
                type="primary",
                key="agreement_export_zip",
            )

            st.download_button(
                "Download Agreement Metrics",
                data=dataframe_to_csv(
                    agreement["metrics"]
                ),
                file_name=prefix + "agreement_metrics.csv",
                mime="text/csv",
                key="agreement_export_csv",
            )

    with right:

        with st.container(border=True):

            st.markdown("### Reference Evaluation")

            evaluation = reports["evaluation"]

            summary = evaluation["summary"]

            st.metric(
                "Reference Agreement",
                f"{summary['agreement_rate']:.2f}%",
            )

            st.write(
                f"Matching labels: "
                f"{summary['matching_labels']}"
            )

            st.write(
                f"Mismatched labels: "
                f"{summary['mismatched_labels']}"
            )

            st.write(
                f"Coverage: "
                f"{summary['coverage_rate']:.2f}%"
            )

            st.download_button(
                "Download Evaluation ZIP",
                data=evaluation["archive"],
                file_name=prefix + "reference_evaluation.zip",
                mime="application/zip",
                type="primary",
                key="reference_export_zip",
            )

            st.download_button(
                "Download Evaluation Metrics",
                data=dataframe_to_csv(
                    evaluation["metrics"]
                ),
                file_name=prefix + "reference_metrics.csv",
                mime="text/csv",
                key="reference_export_csv",
            )

    st.divider()

    st.subheader("Dataset quality report")

    quality = reports["quality"]

    metrics = quality["quality_metrics"]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Valid Labels",
        metrics["valid_labels"],
    )

    col2.metric(
        "Invalid Labels",
        metrics["invalid_labels"],
    )

    col3.metric(
        "Missing Labels",
        metrics["missing_labels"],
    )

    with st.expander("Preview quality report"):

        st.json(quality)

    st.download_button(
        "Download Quality Report JSON",
        data=dictionary_to_json(quality),
        file_name=prefix + "quality_report.json",
        mime="application/json",
        type="primary",
        key="quality_export_json",
    )


# ACTIVE ADJUDICATION WORKSPACE

def render_workspace_exports():

    st.subheader("Active adjudication workspace")

    if "adj_workspace" not in st.session_state:

        st.info(
            "Open the Adjudication Workspace first "
            "to initialize your review session."
        )
        return

    workspace = st.session_state["adj_workspace"]

    name = st.session_state.get(
        "adj_workspace_name",
        "Active Workspace",
    )

    st.caption(f"Current workspace: {name}")

    progress = calculate_progress(workspace)

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Disagreements",
        progress["total"],
    )

    col2.metric(
        "Resolved",
        progress["resolved"],
    )

    col3.metric(
        "Pending",
        progress["pending"],
    )

    col4.metric(
        "Completion",
        f"{progress['progress']:.2f}%",
    )

    st.progress(
        progress["progress"] / 100
    )

    st.markdown("")

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.markdown("#### Adjudication Decisions")

            st.write(
                "Export current decisions, including "
                "unresolved disagreements."
            )

            st.download_button(
                "Download Decisions CSV",
                data=export_decisions(workspace),
                file_name="current_decisions.csv",
                mime="text/csv",
                key="workspace_decisions_csv",
            )

            st.download_button(
                "Download Decisions Excel",
                data=dataframe_to_excel(
                    workspace["decisions"],
                    "Decisions",
                ),
                file_name="current_decisions.xlsx",
                mime=EXCEL_MIME,
                key="workspace_decisions_excel",
            )

    with right:

        with st.container(border=True):

            st.markdown("#### Decision History")

            history = workspace["history"]

            st.write(
                f"Recorded decision events: {len(history)}"
            )

            st.download_button(
                "Download History CSV",
                data=export_history(workspace),
                file_name="decision_history.csv",
                mime="text/csv",
                disabled=not bool(history),
                key="workspace_history_csv",
            )

            if history:

                history_df = pd.DataFrame(history)

                st.download_button(
                    "Download History Excel",
                    data=dataframe_to_excel(
                        history_df,
                        "History",
                    ),
                    file_name="decision_history.xlsx",
                    mime=EXCEL_MIME,
                    key="workspace_history_excel",
                )

    st.divider()

    st.subheader("Finalized dataset")

    if not progress["complete"]:

        st.warning(
            f"Final export locked. "
            f"{progress['pending']} disagreements "
            "still require a decision."
        )

        return

    try:

        final = generate_final_dataset(workspace)

    except Exception as error:

        st.error(
            f"Final dataset generation failed: {error}"
        )
        return

    st.success(
        f"Finalized dataset ready: {len(final)} records."
    )

    st.dataframe(
        final.head(20),
        hide_index=True,
        width="stretch",
    )

    col1, col2 = st.columns(2)

    with col1:

        st.download_button(
            "Download Finalized CSV",
            data=dataframe_to_csv(final),
            file_name="finalized_dataset.csv",
            mime="text/csv",
            type="primary",
            key="workspace_final_csv",
        )

    with col2:

        st.download_button(
            "Download Finalized Excel",
            data=dataframe_to_excel(
                final,
                "Finalized Dataset",
            ),
            file_name="finalized_dataset.xlsx",
            mime=EXCEL_MIME,
            type="primary",
            key="workspace_final_excel",
        )