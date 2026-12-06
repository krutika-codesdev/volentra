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
from database import db
from ui.theme import (
    inject_theme,
    render_feedback,
    render_hero,
    render_kpi,
    render_sidebar_brand,
)

inject_theme()
render_sidebar_brand()

applications = list_applications()

connection = db.get_connection()
try:
    dashboard_counts = dict(
        connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM opportunities) AS total_opportunities,
                (SELECT COUNT(*) FROM volunteers) AS total_volunteers,
                (SELECT COUNT(*) FROM ngos) AS total_ngos,
                (SELECT COUNT(*) FROM contributions) AS total_contributions,
                (
                    SELECT COUNT(*)
                    FROM contributions
                    WHERE completion_status = 'Completed'
                ) AS completed_activities,
                COALESCE(
                    (
                        SELECT SUM(hours_contributed)
                        FROM contributions
                        WHERE completion_status = 'Completed'
                    ),
                    0
                ) AS volunteer_hours
            """
        ).fetchone()
    )
    opportunity_rows = [
        dict(row)
        for row in connection.execute(
            """
            SELECT
                opportunities.title AS Opportunity,
                ngos.name AS Organization,
                opportunities.location AS Location,
                COALESCE(opportunities.volunteer_count, 0) AS Openings,
                COUNT(applications.id) AS Applications
            FROM opportunities
            JOIN ngos ON ngos.id = opportunities.ngo_id
            LEFT JOIN applications
                ON applications.opportunity_id = opportunities.id
            GROUP BY
                opportunities.id,
                opportunities.title,
                ngos.name,
                opportunities.location,
                opportunities.volunteer_count
            ORDER BY opportunities.title
            """
        ).fetchall()
    ]
    activity_rows = [
        dict(row)
        for row in connection.execute(
            """
            SELECT
                volunteers.name AS Volunteer,
                opportunities.title AS Opportunity,
                contributions.activity_description AS Activity,
                contributions.hours_contributed AS "Completed Hours",
                contributions.completed_at AS Completed
            FROM contributions
            JOIN applications ON applications.id = contributions.application_id
            JOIN volunteers ON volunteers.id = applications.volunteer_id
            JOIN opportunities ON opportunities.id = applications.opportunity_id
            WHERE contributions.completion_status = 'Completed'
            ORDER BY contributions.id DESC
            """
        ).fetchall()
    ]
finally:
    connection.close()

database_is_empty = (
    dashboard_counts["total_opportunities"] == 0
    and dashboard_counts["total_volunteers"] == 0
    and dashboard_counts["total_ngos"] == 0
    and dashboard_counts["total_contributions"] == 0
    and not applications
)

render_hero(
    "Impact dashboard",
    "A clear view of volunteer engagement, published opportunities, and completed community work.",
    eyebrow="Community impact, in focus",
)

status_notice = st.session_state.pop("dashboard_status_notice", None)
if status_notice:
    render_feedback("success", status_notice)

if database_is_empty:
    st.info("There is no database data to display yet.")
    if st.button("Seed sample demo data", type="primary"):
        seed_sample_applications()
        st.rerun()

accepted_count = sum(
    application.status.value == "Accepted" for application in applications
)
metric_values = (
    ("Total opportunities", dashboard_counts["total_opportunities"]),
    ("Total applications", len(applications)),
    ("Accepted applications", accepted_count),
    ("Completed activities", dashboard_counts["completed_activities"]),
    (
        "Completed volunteer hours",
        f"{dashboard_counts['volunteer_hours']:,.15g}",
    ),
)
with st.grid("auto", min_column_width=175, gap="small"):
    for label, value in metric_values:
        render_kpi(label, value)

with st.container(border=True):
    st.subheader("Application workflow")
    status_filter = st.selectbox(
        "Filter applications by status",
        options=("All statuses",) + APPLICATION_STATUSES,
    )

    if applications:
        application_by_id = {
            application.application_id: application for application in applications
        }
        workflow_columns = st.columns(
            [2, 1, 1],
            vertical_alignment="bottom",
        )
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

        if workflow_columns[2].button(
            "Update status",
            type="primary",
            width="stretch",
        ):
            try:
                updated_application = update_application_status(
                    selected_application_id,
                    new_status,
                )
            except (ApplicationNotFoundError, ValueError) as error:
                render_feedback("error", str(error))
            else:
                st.session_state["dashboard_status_notice"] = (
                    f"{updated_application.volunteer_name}'s application is "
                    f"{updated_application.status.value}."
                )
                st.rerun()
    else:
        st.info("No applications are available for status review.")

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
    )
    st.echarts_chart(
        {
            "dataset": {"source": status_chart},
            "tooltip": {"trigger": "axis"},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "minInterval": 1},
            "series": [
                {
                    "type": "bar",
                    "encode": {"x": "Status", "y": "Applications"},
                    "label": {"show": True, "position": "top"},
                }
            ],
        },
        alt="Application counts across pending, accepted, and rejected statuses",
    )

with opportunity_column:
    st.subheader("Opportunities")
    if opportunity_rows:
        st.dataframe(
            pd.DataFrame(opportunity_rows),
            hide_index=True,
            width="stretch",
            alt="Published opportunities and their application counts",
        )
    else:
        st.info("No opportunities have been published yet.")

st.subheader("Completed activities")
if activity_rows:
    st.dataframe(
        pd.DataFrame(activity_rows),
        hide_index=True,
        width="stretch",
        alt="Recorded completed volunteer activities and contributed hours",
    )
else:
    st.info("No completed volunteer activities have been recorded yet.")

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
        alt="Applications with volunteer, opportunity, status, and update date",
    )
else:
    st.info("No applications match this status filter.")
