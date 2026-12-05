"""Impact overview for the Volentra volunteer-matching platform."""

import pandas as pd
import streamlit as st

from backend.application_service import (
    APPLICATION_STATUSES,
    ApplicationNotFoundError,
    list_applications,
    seed_sample_applications,
    update_application_status,
)


st.title("Impact Dashboard")
st.caption("A snapshot of volunteer engagement and opportunity activity.")

# These are in-memory examples until the dashboard is connected to persistence.
OPPORTUNITY_COUNT = 12
COMPLETED_ACTIVITIES = 86
VOLUNTEER_HOURS = 1240

seed_sample_applications()
applications = list_applications()
accepted_count = sum(application.status.value == "Accepted" for application in applications)

metric_columns = st.columns(5)
metric_columns[0].metric("Total Opportunities", OPPORTUNITY_COUNT)
metric_columns[1].metric("Total Applications", len(applications))
metric_columns[2].metric("Accepted Volunteers", accepted_count)
metric_columns[3].metric("Completed Activities", COMPLETED_ACTIVITIES)
metric_columns[4].metric("Volunteer Hours", f"{VOLUNTEER_HOURS:,}")

st.caption(
    "Application metrics use the in-memory workflow examples; opportunity, "
    "activity, and hour totals are illustrative placeholders."
)
st.divider()

st.subheader("Application workflow preview")
status_filter = st.selectbox(
    "Filter applications by status",
    options=("All statuses",) + APPLICATION_STATUSES,
)

application_by_id = {
    application.application_id: application for application in applications
}
workflow_columns = st.columns([2, 1, 1])
selected_application_id = workflow_columns[0].selectbox(
    "Application",
    options=list(application_by_id),
    format_func=lambda application_id: (
        f"{application_by_id[application_id].volunteer_name} — "
        f"{application_by_id[application_id].opportunity_title} "
        f"({application_by_id[application_id].status.value})"
    ),
)
new_status = workflow_columns[1].selectbox(
    "Change status to",
    options=APPLICATION_STATUSES,
    key="dashboard_new_application_status",
)

if workflow_columns[2].button("Update status", width="stretch"):
    try:
        updated_application = update_application_status(
            selected_application_id,
            new_status,
        )
    except (ApplicationNotFoundError, ValueError) as error:
        st.error(str(error))
    else:
        st.success(
            f"{updated_application.volunteer_name}'s application is "
            f"{updated_application.status.value}."
        )

# Refresh after a workflow update so the chart and table reflect the change.
applications = list_applications()
status_counts = {
    status: sum(application.status.value == status for application in applications)
    for status in APPLICATION_STATUSES
}

chart_column, opportunity_column = st.columns([1, 1])
with chart_column:
    st.subheader("Applications by status")
    status_chart = pd.DataFrame(
        [
            {"Status": status, "Applications": count}
            for status, count in status_counts.items()
        ]
    ).set_index("Status")
    st.bar_chart(status_chart)

with opportunity_column:
    st.subheader("Opportunity snapshot")
    opportunity_snapshot = [
        {
            "Opportunity": "Community Garden Volunteer",
            "Applications": 14,
            "Openings": 6,
        },
        {
            "Opportunity": "Youth Mentoring Program",
            "Applications": 9,
            "Openings": 4,
        },
        {
            "Opportunity": "Neighborhood Food Drive",
            "Applications": 18,
            "Openings": 10,
        },
    ]
    st.dataframe(
        opportunity_snapshot,
        hide_index=True,
        width="stretch",
    )

st.subheader("Application records")
visible_applications = [
    application
    for application in applications
    if status_filter == "All statuses"
    or application.status.value == status_filter
]
if visible_applications:
    application_rows = [
        {
            "Volunteer": application.volunteer_name,
            "Opportunity": application.opportunity_title,
            "Status": application.status.value,
            "Last updated": application.updated_at.strftime("%Y-%m-%d"),
        }
        for application in visible_applications
    ]
    st.dataframe(
        application_rows,
        hide_index=True,
        width="stretch",
    )
else:
    st.info("No applications match this status filter.")