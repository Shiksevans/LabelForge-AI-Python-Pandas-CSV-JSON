"""LabelForge AI - Interactive Adjudication Workspace."""

from pathlib import Path
from uuid import uuid4

import pandas as pd
import streamlit as st
from src import lf_brand as lf

from src.expanded_adjudication import NAME, create_expanded_workspace, queue_page
from src.adjudication_utils import (
    create_workspace,
    create_demo_workspace,
    calculate_progress,
    save_decision,
    reopen_decision,
    filter_decisions,
    export_decisions,
    export_history,
    export_final_dataset,
)

from src.dashboard_utils import (
    read_uploaded_dataset,
    read_uploaded_schema,
)

from src.session_utils import (
    create_session_backup,
    restore_session_backup,
    generate_backup_filename,
)

from src.schema_config import (
    DEFAULT_ALLOWED,
    load_schema,
)


ROOT = Path(__file__).resolve().parents[1]


def initialize_workspace(workspace, name):

    st.session_state["adj_workspace"] = workspace
    st.session_state["adj_workspace_name"] = name
    st.session_state["adj_workspace_id"] = uuid4().hex


def render_adjudication_page():

    # HEADER

    lf.banner(
        'HUMAN REVIEW & QUALITY ASSURANCE',
        'Adjudication Workspace',
        'Resolve reviewer disagreements, document decisions and generate finalized datasets.',
    )

    # INITIALIZE SESSION

    if "adj_workspace" not in st.session_state:

        try:

            initialize_workspace(
                create_demo_workspace(),
                "Synthetic Demonstration",
            )

        except Exception as error:

            st.error(
                f"Unable to initialize workspace: {error}"
            )
            return

    # WORKSPACE MANAGEMENT

    with st.expander("Workspace settings"):

        mode = st.radio(
            "Select workspace source",
            [
                "Demonstration",
                NAME,
                "Upload Reviewer Files",
            ],
            horizontal=True,
            key="adj_mode",
        )

        st.warning(
            "Starting a new workspace replaces current "
            "decisions. Download your work first."
        )

        if mode == "Demonstration":

            if st.button(
                "Start fresh demonstration",
                key="adj_reset_demo",
            ):

                initialize_workspace(
                    create_demo_workspace(),
                    "Synthetic Demonstration",
                )

                st.rerun()

        elif mode == NAME:
            st.caption("1,000 synthetic records with 300 simulated disagreements.")
            if st.button("Start expanded demonstration", key="adj_start_expanded"):
                try:
                    new_workspace = create_expanded_workspace()
                except (OSError, ValueError) as exc:
                    st.error(f"Could not load expanded reviewers: {exc}")
                else:
                    initialize_workspace(new_workspace, NAME)
                    st.rerun()

        else:

            schema_choice = st.selectbox(
                "Annotation schema",
                [
                    "Customer Support",
                    "LLM Response Evaluation",
                    "Upload Custom JSON",
                ],
                key="adj_schema_choice",
            )

            schema = None

            try:

                if schema_choice == "Customer Support":

                    schema = DEFAULT_ALLOWED

                elif schema_choice == "LLM Response Evaluation":

                    schema = load_schema(
                        ROOT / "examples/custom_schema.json"
                    )

                else:

                    schema_file = st.file_uploader(
                        "Custom JSON schema",
                        type=["json"],
                        key="adj_schema_upload",
                    )

                    if schema_file is not None:

                        schema = read_uploaded_schema(
                            schema_file.getvalue()
                        )

            except (ValueError, OSError) as error:

                st.error(str(error))

            col1, col2, col3 = st.columns(3)

            with col1:

                source_file = st.file_uploader(
                    "Source dataset",
                    type=["csv", "xlsx"],
                    key="adj_source",
                )

            with col2:

                reviewer_a_file = st.file_uploader(
                    "Reviewer A",
                    type=["csv", "xlsx"],
                    key="adj_reviewer_a",
                )

            with col3:

                reviewer_b_file = st.file_uploader(
                    "Reviewer B",
                    type=["csv", "xlsx"],
                    key="adj_reviewer_b",
                )

            ready = all(
                item is not None
                for item in [
                    source_file,
                    reviewer_a_file,
                    reviewer_b_file,
                    schema,
                ]
            )

            if st.button(
                "Create adjudication workspace",
                disabled=not ready,
                type="primary",
            ):

                try:

                    source = read_uploaded_dataset(
                        source_file.name,
                        source_file.getvalue(),
                    )

                    reviewer_a = read_uploaded_dataset(
                        reviewer_a_file.name,
                        reviewer_a_file.getvalue(),
                    )

                    reviewer_b = read_uploaded_dataset(
                        reviewer_b_file.name,
                        reviewer_b_file.getvalue(),
                    )

                    workspace = create_workspace(
                        source,
                        reviewer_a,
                        reviewer_b,
                        schema=schema,
                    )

                    initialize_workspace(
                        workspace,
                        "Uploaded Reviewer Datasets",
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Workspace creation failed: {error}"
                    )

    # CURRENT WORKSPACE

    workspace = st.session_state["adj_workspace"]

    workspace_id = st.session_state[
        "adj_workspace_id"
    ]

    workspace_name = st.session_state[
        "adj_workspace_name"
    ]

    progress = calculate_progress(workspace)

    st.caption(
        f"Active workspace: {workspace_name}"
    )

    if workspace_name in ("Synthetic Demonstration", NAME):

        st.info(
            "You are reviewing disagreements between "
            "two simulated annotators."
        )

    if "adj_notice" in st.session_state:

        st.success(
            st.session_state.pop("adj_notice")
        )

    # SESSION RECOVERY CENTER

    with st.expander(
        "Save & Restore Workspace",
        expanded=False,
    ):

        st.caption(
            "Save your current progress or resume "
            "a previously downloaded workspace."
        )

        save_column, restore_column = st.columns(2)

        with save_column:

            with st.container(border=True):

                st.markdown("#### Save Workspace")

                st.write(
                    "Download your datasets, decisions, "
                    "rationales and review history."
                )

                st.metric(
                    "Saved Decisions",
                    progress["resolved"],
                )

                try:

                    backup_data = create_session_backup(
                        workspace,
                        workspace_name,
                    )

                    st.caption(
                        f"Backup size: "
                        f"{len(backup_data) / 1024:.2f} KB"
                    )

                    st.download_button(
                        "Download Workspace Backup",
                        data=backup_data,
                        file_name=generate_backup_filename(),
                        mime="application/json",
                        type="primary",
                        key=f"backup_{workspace_id}",
                    )

                except (ValueError, TypeError) as error:

                    st.warning(
                        f"Backup unavailable: {error}"
                    )

        with restore_column:

            with st.container(border=True):

                st.markdown("#### Restore Workspace")

                st.write(
                    "Upload a previously saved "
                    "LabelForge AI backup file."
                )

                recovery_file = st.file_uploader(
                    "Select workspace backup",
                    type=["json"],
                    key=f"recover_file_{workspace_id}",
                )

                confirm_restore = st.checkbox(
                    "Replace my current workspace",
                    key=f"confirm_restore_{workspace_id}",
                )

                restore_ready = (
                    recovery_file is not None
                    and confirm_restore
                )

                if st.button(
                    "Restore Workspace",
                    type="primary",
                    disabled=not restore_ready,
                    key=f"restore_button_{workspace_id}",
                ):

                    try:

                        with st.spinner(
                            "Validating and restoring workspace..."
                        ):

                            restored = restore_session_backup(
                                recovery_file.getvalue()
                            )

                        initialize_workspace(
                            restored["workspace"],
                            restored["workspace_name"],
                        )

                        restored_progress = restored["progress"]

                        st.session_state["adj_notice"] = (
                            "Workspace restored successfully. "
                            f"{restored_progress['resolved']} "
                            "decisions recovered."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Unable to restore workspace: {error}"
                        )

        st.warning(
            "Workspace backups contain readable datasets "
            "and decision history. Store them securely. "
            "Only restore trusted backup files."
        )

    # PROGRESS OVERVIEW

    st.subheader("Adjudication progress")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Disagreements",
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

    st.markdown("")

    st.progress(
        progress["progress"] / 100,
        text=(
            f"{progress['resolved']} of "
            f"{progress['total']} decisions completed"
        ),
    )

    if progress["complete"]:

        st.success(
            "All disagreements resolved. "
            "Your finalized dataset is ready."
        )

    else:

        st.warning(
            f"{progress['pending']} disagreements "
            "require a decision before final export."
        )

    st.divider()

    # REVIEW QUEUE

    st.subheader("Review queue")

    col1, col2, col3 = st.columns(3)

    with col1:

        status_filter = st.selectbox(
            "Decision status",
            ["All", "Pending", "Resolved"],
            key=f"status_{workspace_id}",
        )

    with col2:

        field_filter = st.selectbox(
            "Annotation field",
            ["All"] + list(workspace["schema"].keys()),
            key=f"field_{workspace_id}",
        )

    with col3:

        search = st.text_input(
            "Search records",
            placeholder="Record ID or keyword",
            key=f"search_{workspace_id}",
        )

    filtered = filter_decisions(
        workspace,
        status=status_filter,
        field=field_filter,
        search=search,
    )

    matched = len(filtered)
    if matched:
        if progress["total"] > 25:
            left, right = st.columns(2)
            size = left.selectbox("Rows per page", [10, 25, 50, 100], index=1,
                                  key=f"adj_size_{workspace_id}")
            page_key = f"adj_page_{workspace_id}"
            filter_key = f"adj_filters_{workspace_id}"
            criteria = (status_filter, field_filter, search, size)
            previous = st.session_state.get(page_key, 1)
            if st.session_state.get(filter_key) != criteria:
                previous = 1
            st.session_state[filter_key] = criteria
            filtered, current, pages = queue_page(filtered, previous, size)
            if st.session_state.get(page_key) != current:
                st.session_state[page_key] = current
            right.selectbox("Queue page", list(range(1, pages + 1)), key=page_key)
            first = (current - 1) * size + 1
            st.caption(f"Showing {first} to {first + len(filtered) - 1} of {matched} matches "
                       f"({progress['total']} total disagreements).")
        else:
            st.caption(f"Showing {matched} of {progress['total']} disagreements.")

        # Format a copy so filters, saved decisions and exports keep raw values.
        labels = {
            "record_id": "Record ID",
            "field": "Annotation Field",
            "annotator_a_label": "Reviewer A",
            "annotator_b_label": "Reviewer B",
            "adjudication_status": "Status",
            "adjudicated_label": "Final Decision",
        }
        preview = filtered[list(labels)].copy()
        for column in ("field", "annotator_a_label", "annotator_b_label", "adjudicated_label"):
            preview[column] = preview[column].replace({
                "billing": "Billing",
                "shipping": "Shipping",
                "positive": "Positive",
                "negative": "Negative",
                "neutral": "Neutral",
                "mixed": "Mixed",
                "low": "Low",
                "medium": "Medium",
                "high": "High",
                "intent": "Intent", "review_required": "Review Required",
                "sentiment": "Sentiment", "urgency": "Urgency",
                "technical_support": "Technical Support", "account_access": "Account Access",
                "product_feedback": "Product Feedback", "human_review": "Human Review",
                "no_review": "No Review",
            })
        preview["adjudication_status"] = preview["adjudication_status"].replace({
            "pending": "🟠 Pending", "resolved": "🟢 Resolved",
        })
        st.dataframe(preview.rename(columns=labels), hide_index=True, width="stretch")

        # RECORD SELECTION

        st.divider()

        st.subheader("Decision workspace")

        selected_index = st.selectbox(
            "Select a disagreement to review",
            options=filtered.index.tolist(),
            format_func=lambda i: (
                f"{filtered.loc[i, 'record_id']} | "
                f"{filtered.loc[i, 'field']} | "
                f"{filtered.loc[i, 'adjudication_status']}"
            ),
            key=f"record_{workspace_id}_{filtered.index[0]}_{filtered.index[-1]}",
        )

        row = filtered.loc[selected_index]

        record_id = row["record_id"]
        field = row["field"]

        # SOURCE MESSAGE

        with st.container(border=True):

            st.markdown("#### Source message")

            st.caption(
                f"Record ID: {record_id} | "
                f"Field: {field}"
            )

            st.text(row["text"])

        # REVIEWER COMPARISON

        left, right = st.columns(2)

        with left:

            with st.container(border=True):

                st.markdown("#### Reviewer A")

                st.info(
                    row["annotator_a_label"]
                    .replace("_", " ")
                    .title()
                )

        with right:

            with st.container(border=True):

                st.markdown("#### Reviewer B")

                st.warning(
                    row["annotator_b_label"]
                    .replace("_", " ")
                    .title()
                )

        # FINAL DECISION

        st.markdown("### Final decision")

        labels = sorted(workspace["schema"][field])

        current_label = row["adjudicated_label"]

        default_index = (
            labels.index(current_label)
            if current_label in labels
            else None
        )

        revision = len(workspace["history"])

        decision_key = (
            f"{workspace_id}_{selected_index}_{revision}"
        )

        with st.form(
            key=f"decision_form_{decision_key}"
        ):

            final_label = st.selectbox(
                "Select final annotation label",
                options=labels,
                index=default_index,
                placeholder="Choose a permitted label",
                format_func=lambda value: (
                    value.replace("_", " ").title()
                ),
            )

            rationale = st.text_area(
                "Decision rationale",
                value=row["adjudication_rationale"],
                placeholder=(
                    "Explain why this label is appropriate "
                    "using the source text and annotation "
                    "guidelines."
                ),
                height=140,
            )

            submit = st.form_submit_button(
                "Save decision",
                type="primary",
            )

            if submit:

                if final_label is None:

                    st.error(
                        "Select a final annotation label."
                    )

                else:

                    try:

                        save_decision(
                            workspace,
                            record_id,
                            field,
                            final_label,
                            rationale,
                        )

                        st.session_state["adj_notice"] = (
                            f"Decision saved for {record_id}."
                        )

                        st.rerun()

                    except ValueError as error:

                        st.error(str(error))

        # REOPEN RESOLVED DECISION

        if row["adjudication_status"] == "resolved":

            if st.button(
                "Reopen decision",
                key=f"reopen_{decision_key}",
            ):

                try:

                    reopen_decision(
                        workspace,
                        record_id,
                        field,
                    )

                    st.session_state["adj_notice"] = (
                        f"Decision reopened for {record_id}."
                    )

                    st.rerun()

                except ValueError as error:

                    st.error(str(error))

    else:

        st.info(
            "No disagreements match the selected filters."
        )

    # DECISION HISTORY

    st.divider()

    st.subheader("Decision history")

    history = workspace["history"]

    if history:

        st.dataframe(
            pd.DataFrame(history),
            hide_index=True,
            width="stretch",
        )

    else:

        st.info(
            "Your decision history will appear here."
        )

    # EXPORT CENTER

    st.divider()

    st.subheader("Export adjudication results")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.download_button(
            "Download decisions",
            data=export_decisions(workspace),
            file_name="adjudication_decisions.csv",
            mime="text/csv",
        )

    with col2:

        st.download_button(
            "Download history",
            data=export_history(workspace),
            file_name="decision_history.csv",
            mime="text/csv",
            disabled=not bool(history),
        )

    with col3:

        if progress["complete"]:

            try:

                final_data = export_final_dataset(
                    workspace
                )

                st.download_button(
                    "Download finalized dataset",
                    data=final_data,
                    file_name="finalized_dataset.csv",
                    mime="text/csv",
                    type="primary",
                )

            except Exception as error:

                st.error(
                    f"Final export failed: {error}"
                )

        else:

            st.button(
                "Final export locked",
                disabled=True,
            )

    st.caption(
        "Decisions are stored during your active browser "
        "session. Download your work before refreshing "
        "the browser or starting a new workspace."
    )