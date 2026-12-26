from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.schema_config import DEFAULT_ALLOWED


# APPLICATION CONFIGURATION

st.set_page_config(
    page_title="LabelForge AI",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"

PRIMARY = "#0D9488"
NAVY = "#0F172A"
BLUE = "#2563EB"

COLORS = [
    "#0D9488",
    "#2563EB",
    "#7C3AED",
    "#F59E0B",
    "#E11D48",
    "#0891B2",
]


# DASHBOARD STYLING

st.markdown(
    """
    <style>

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
    }

    [data-testid="stMetric"] {
        background: white;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 22px;
        box-shadow: 0 3px 12px rgba(15,23,42,0.04);
    }

    [data-testid="stMetricValue"] {
        color: #0F172A;
        font-weight: 700;
    }

    [data-testid="stMetricLabel"] {
        color: #64748B;
    }

    [data-testid="stSidebar"] {
        border-right: 1px solid #E2E8F0;
    }

    .hero {
        background: linear-gradient(
            120deg, #0F172A 0%, #134E4A 100%
        );
        padding: 32px;
        border-radius: 18px;
        margin-bottom: 24px;
    }

    .hero-title {
        color: white;
        font-size: 34px;
        font-weight: 750;
        margin-bottom: 8px;
    }

    .hero-description {
        color: #CBD5E1;
        font-size: 16px;
    }

    .hero-tag {
        color: #5EEAD4;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 2px;
        margin-bottom: 12px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# SIDEBAR

with st.sidebar:
    st.markdown("## ◆ LabelForge AI")
    st.caption("ANNOTATION INTELLIGENCE LAB")

    st.divider()

    st.markdown("### Workspace")

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Dataset Explorer",
            "Schema Manager",
            "Upload & Validation",
            "Reviewer Agreement",
            "Reference Evaluation",
            "Adjudication Workspace",
            "Export Center",
        ],
        label_visibility="collapsed",
    )

    st.divider()

    st.markdown("### Dataset")

    dataset_options = {
        "Reference Dataset": "annotation_dataset.csv",
        "Adjudicated Dataset": "adjudicated_dataset.csv",
        "Simulated Reviewer A": "simulated_annotator_a.csv",
        "Simulated Reviewer B": "simulated_annotator_b.csv",
        "Expanded Reference Dataset": "expanded/reference_dataset.csv",
        "Expanded Adjudicated Dataset": "expanded/adjudicated_dataset.csv",
        "Expanded Reviewer A": "expanded/reviewer_a.csv",
        "Expanded Reviewer B": "expanded/reviewer_b.csv",
    }

    selected_dataset = st.selectbox(
        "Active dataset",
        list(dataset_options.keys()),
    )

    st.divider()

    st.caption("LabelForge AI")
    st.caption("Developed by Evans Shikutwa")
    st.caption("Synthetic demonstration data")

# CENTRALIZED EXPORT CENTER

if page == "Export Center":
    from src.export_page import render_export_page

    render_export_page()
    st.stop()


# INTERACTIVE ADJUDICATION WORKSPACE

if page == "Adjudication Workspace":
    from src.adjudication_page import render_adjudication_page

    render_adjudication_page()
    st.stop()


# REFERENCE EVALUATION ANALYTICS

if page == "Reference Evaluation":
    from src.reference_page import render_reference_page

    render_reference_page()
    st.stop()


# REVIEWER AGREEMENT ANALYTICS

if page == "Reviewer Agreement":
    from src.agreement_page import render_agreement_page

    render_agreement_page()
    st.stop()


# UPLOAD AND VALIDATION CENTER

if page == "Upload & Validation":
    from src.upload_page import render_upload_page

    render_upload_page()
    st.stop()

# LOAD DATASET

dataset_path = DATA_DIR / dataset_options[selected_dataset]

if not dataset_path.exists():
    st.error(f"Dataset unavailable: {dataset_path.name}")
    st.stop()

try:
    df = pd.read_csv(
        dataset_path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8-sig",
    )
except (OSError, ValueError) as error:
    st.error(f"Unable to load dataset: {error}")
    st.stop()

required_columns = [
    "record_id",
    "text",
    *DEFAULT_ALLOWED.keys(),
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:
    st.error(f"Missing columns: {missing_columns}")
    st.stop()


# OVERVIEW PAGE

if page == "Overview":

    st.markdown(
        """
        <div class="hero">
            <div class="hero-tag">
                DATA ANNOTATION & QUALITY ASSURANCE
            </div>
            <div class="hero-title">
                LabelForge AI
            </div>
            <div class="hero-description">
                Explore annotation quality, label distributions
                and customer-support datasets.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.subheader("Dataset overview")
    st.caption(f"Currently viewing: {selected_dataset}")

    total_records = len(df)

    label_fields = list(DEFAULT_ALLOWED)

    total_labels = total_records * len(label_fields)

    valid_labels = sum(
        int(df[field].isin(DEFAULT_ALLOWED[field]).sum())
        for field in label_fields
    )

    validity = (
        valid_labels / total_labels * 100
        if total_labels
        else 0
    )

    review_count = int(
        (df["review_required"] == "human_review").sum()
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Records",
        f"{total_records:,}",
    )

    col2.metric(
        "Annotation Fields",
        len(label_fields),
    )

    col3.metric(
        "Label Validity",
        f"{validity:.1f}%",
    )

    col4.metric(
        "Human Review",
        review_count,
    )

    st.markdown("")

    left, right = st.columns(2)

    with left:
        with st.container(border=True):

            st.subheader("Intent distribution")

            intent_counts = (
                df["intent"]
                .value_counts()
                .rename_axis("Intent")
                .reset_index(name="Records")
            )

            intent_counts["Intent"] = (
                intent_counts["Intent"]
                .str.replace("_", " ")
                .str.title()
            )

            fig = px.bar(
                intent_counts,
                x="Records",
                y="Intent",
                orientation="h",
                text="Records",
                color="Intent",
                color_discrete_sequence=COLORS,
            )

            fig.update_layout(
                showlegend=False,
                height=350,
                paper_bgcolor="white",
                plot_bgcolor="white",
                margin=dict(l=10, r=30, t=20, b=10),
                yaxis_title=None,
                xaxis_title=None,
                font=dict(color=NAVY),
            )

            fig.update_yaxes(
                categoryorder="total ascending"
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

    with right:
        with st.container(border=True):

            st.subheader("Sentiment distribution")

            sentiment_counts = (
                df["sentiment"]
                .value_counts()
                .rename_axis("Sentiment")
                .reset_index(name="Records")
            )

            fig = px.pie(
                sentiment_counts,
                names="Sentiment",
                values="Records",
                hole=0.65,
                color="Sentiment",
                color_discrete_map={
                    "positive": "#0D9488",
                    "negative": "#E11D48",
                    "neutral": "#64748B",
                    "mixed": "#F59E0B",
                },
            )

            fig.update_layout(
                height=350,
                paper_bgcolor="white",
                margin=dict(l=10, r=10, t=20, b=20),
                legend=dict(
                    orientation="h",
                    x=0.5,
                    xanchor="center",
                    y=-0.1,
                ),
            )

            fig.add_annotation(
                text=f"<b>{total_records}</b><br>Records",
                x=0.5,
                y=0.5,
                showarrow=False,
                font=dict(size=20, color=NAVY),
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

    with st.container(border=True):

        st.subheader("Urgency breakdown")

        urgency_counts = (
            df["urgency"]
            .value_counts()
            .reindex(["low", "medium", "high"], fill_value=0)
            .rename_axis("Urgency")
            .reset_index(name="Records")
        )

        fig = px.bar(
            urgency_counts,
            x="Urgency",
            y="Records",
            text="Records",
            color="Urgency",
            color_discrete_map={
                "low": "#0D9488",
                "medium": "#F59E0B",
                "high": "#E11D48",
            },
        )

        fig.update_layout(
            height=300,
            showlegend=False,
            paper_bgcolor="white",
            plot_bgcolor="white",
            margin=dict(l=10, r=10, t=20, b=10),
            xaxis_title=None,
            yaxis_title=None,
        )

        st.plotly_chart(fig, width="stretch")

    st.subheader("Dataset preview")

    st.dataframe(
        df.head(10),
        width="stretch",
        hide_index=True,
    )

    st.caption(
        "Label validity measures whether values belong to "
        "the configured label sets. It does not establish "
        "annotation accuracy."
    )


# DATASET EXPLORER

elif page == "Dataset Explorer":

    st.title("Dataset Explorer")

    st.write(
        "Search, filter and export annotation records."
    )

    search = st.text_input(
        "Search customer messages",
        placeholder="Enter a keyword...",
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        intent = st.multiselect(
            "Intent",
            sorted(df["intent"].unique()),
        )

    with col2:
        sentiment = st.multiselect(
            "Sentiment",
            sorted(df["sentiment"].unique()),
        )

    with col3:
        urgency = st.multiselect(
            "Urgency",
            sorted(df["urgency"].unique()),
        )

    filtered = df.copy()

    if search:
        filtered = filtered[
            filtered["text"].str.contains(
                search,
                case=False,
                regex=False,
                na=False,
            )
        ]

    if intent:
        filtered = filtered[
            filtered["intent"].isin(intent)
        ]

    if sentiment:
        filtered = filtered[
            filtered["sentiment"].isin(sentiment)
        ]

    if urgency:
        filtered = filtered[
            filtered["urgency"].isin(urgency)
        ]

    st.metric("Matching records", len(filtered))

    st.dataframe(
        filtered,
        width="stretch",
        hide_index=True,
    )

    st.download_button(
        "Download filtered CSV",
        data=filtered.to_csv(index=False).encode("utf-8-sig"),
        file_name="filtered_annotations.csv",
        mime="text/csv",
        type="primary",
    )


# SCHEMA MANAGER

elif page == "Schema Manager":

    st.title("Schema Manager")

    st.write(
        "Inspect the annotation fields and permitted labels."
    )

    schema_choice = st.selectbox(
        "Select schema",
        [
            "Customer Support",
            "LLM Response Evaluation",
        ],
    )

    if schema_choice == "Customer Support":
        schema = DEFAULT_ALLOWED
    else:
        from src.schema_config import load_schema

        schema_path = ROOT / "examples/custom_schema.json"

        try:
            schema = load_schema(schema_path)
        except (OSError, ValueError) as error:
            st.error(str(error))
            st.stop()

    col1, col2 = st.columns(2)

    col1.metric("Annotation fields", len(schema))

    col2.metric(
        "Permitted labels",
        sum(len(values) for values in schema.values()),
    )

    st.divider()

    for field, labels in schema.items():

        with st.container(border=True):

            st.markdown(
                f"#### {field.replace('_', ' ').title()}"
            )

            st.write(" · ".join(sorted(labels)))


# FOOTER

st.divider()

st.caption(
    "LabelForge AI | Annotation Intelligence Lab | "
    "Synthetic data demonstration"
)