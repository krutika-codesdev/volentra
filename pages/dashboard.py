"""Impact overview for the Volentra volunteer-matching platform."""

import pandas as pd
import streamlit as st

from database import db
from ui.theme import (
    inject_theme,
    render_hero,
    render_kpi,
    render_sidebar_brand,
    status_badge_html,
)

inject_theme()
render_sidebar_brand()

connection = db.get_connection()
try:
    dashboard_counts = dict(
        connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM opportunities) AS published_opportunities,
                (SELECT COUNT(*) FROM applications) AS total_applications,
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
    application_rows = [
        dict(row)
        for row in connection.execute(
            """
            SELECT
                volunteers.name AS Volunteer,
                opportunities.title AS Opportunity,
                applications.status AS Status,
                COALESCE(
                    SUBSTR(application_metadata.updated_at, 1, 10),
                    'Not available'
                ) AS "Last updated"
            FROM applications
            JOIN volunteers ON volunteers.id = applications.volunteer_id
            JOIN opportunities ON opportunities.id = applications.opportunity_id
            LEFT JOIN application_metadata
                ON application_metadata.application_id = applications.id
            ORDER BY applications.id DESC
            """
        ).fetchall()
    ]
    status_rows = connection.execute(
        """
        SELECT status, COUNT(*) AS application_count
        FROM applications
        GROUP BY status
        """
    ).fetchall()
finally:
    connection.close()

render_hero(
    "Impact dashboard",
    "A clear view of volunteer engagement, published opportunities, and completed community work.",
    eyebrow="Community impact, in focus",
)

metric_values = (
    ("Published opportunities", dashboard_counts["published_opportunities"]),
    ("Total applications", dashboard_counts["total_applications"]),
    (
        "Completed activities / verified contributions",
        dashboard_counts["completed_activities"],
    ),
    (
        "Completed volunteer hours",
        f"{dashboard_counts['volunteer_hours']:,.15g}",
    ),
)
with st.grid("auto", min_column_width=175, gap="small"):
    for label, value in metric_values:
        render_kpi(label, value)

chart_column, opportunity_column = st.columns([1, 1])
with chart_column:
    st.subheader("Applications by status")
    if status_rows:
        status_counts = {
            row["status"]: row["application_count"] for row in status_rows
        }
        status_chart = pd.DataFrame(
            [
                {"Status": status, "Applications": status_counts.get(status, 0)}
                for status in ("Pending", "Accepted", "Rejected")
            ]
        )
        st.bar_chart(
            status_chart,
            x="Status",
            y="Applications",
            color="#0F766E",
        )
    else:
        st.info("No application records are available to chart yet.")

with opportunity_column:
    st.subheader("Published Opportunities")
    if opportunity_rows:
        st.dataframe(
            pd.DataFrame(opportunity_rows),
            hide_index=True,
            width="stretch",
            alt="Published opportunities and their application counts",
        )
    else:
        st.info("No opportunities have been published yet.")

st.subheader("Completed Activities")
if activity_rows:
    st.dataframe(
        pd.DataFrame(activity_rows),
        hide_index=True,
        width="stretch",
        alt="Recorded completed volunteer activities and contributed hours",
    )
else:
    st.info("No completed volunteer activities have been recorded yet.")

st.subheader("Application Records")
if application_rows:
    header_columns = st.columns([2, 2, 1, 1])
    for column, heading in zip(
        header_columns,
        ("Volunteer", "Opportunity", "Status", "Last updated"),
    ):
        column.markdown(f"**{heading}**")

    for application in application_rows:
        row_columns = st.columns([2, 2, 1, 1], vertical_alignment="center")
        row_columns[0].write(application["Volunteer"])
        row_columns[1].write(application["Opportunity"])
        row_columns[2].markdown(
            status_badge_html(application["Status"]),
            unsafe_allow_html=True,
        )
        row_columns[3].write(application["Last updated"])
else:
    st.info("No application records are available yet.")
