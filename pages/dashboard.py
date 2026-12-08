"""Impact overview for the Volentra volunteer-matching platform."""

from html import escape

import altair as alt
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

db.init_db()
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
        "Verified activities",
        dashboard_counts["completed_activities"],
    ),
    (
        "Completed volunteer hours",
        f"{dashboard_counts['volunteer_hours']:,.15g}",
    ),
)
with st.grid(4, gap="small", wrap=False):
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
        status_chart_view = (
            alt.Chart(status_chart)
            .mark_bar(size=24)
            .encode(
                x=alt.X(
                    "Status:N",
                    sort=["Accepted", "Pending", "Rejected"],
                    axis=alt.Axis(labelAngle=0, title=None),
                ),
                y=alt.Y(
                    "Applications:Q",
                    title="Applications",
                    scale=alt.Scale(domainMin=0),
                    axis=alt.Axis(tickMinStep=1),
                ),
                tooltip=["Status:N", "Applications:Q"],
            )
            .properties(height=200)
        )
        st.altair_chart(
            status_chart_view,
            width="stretch",
            alt="Application counts by accepted, pending, and rejected status",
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
            column_config={
                "Applications": st.column_config.NumberColumn(
                    "Applications",
                    width="medium",
                )
            },
            alt="Published opportunities and their application counts",
        )
    else:
        st.info("No opportunities have been published yet.")

st.subheader("Completed Activities")
if activity_rows:
    activity_frame = pd.DataFrame(activity_rows)
    activity_frame["Completed"] = (
        pd.to_datetime(activity_frame["Completed"], errors="coerce")
        .dt.strftime("%Y-%m-%d")
        .fillna("Not available")
    )
    st.dataframe(
        activity_frame,
        hide_index=True,
        width="stretch",
        alt="Recorded completed volunteer activities and contributed hours",
    )
else:
    st.info("No completed volunteer activities have been recorded yet.")

st.subheader("Application Records")
if application_rows:
    application_table_rows = "".join(
        (
            "<tr>"
            f'<td data-label="Volunteer">'
            f'{escape(str(application["Volunteer"]))}</td>'
            f'<td data-label="Opportunity">'
            f'{escape(str(application["Opportunity"]))}</td>'
            f'<td data-label="Status">'
            f'{status_badge_html(application["Status"])}</td>'
            f'<td data-label="Last updated">'
            f'{escape(str(application["Last updated"]))}</td>'
            "</tr>"
        )
        for application in application_rows
    )
    st.markdown(
        (
            '<div class="volentra-application-table__wrapper">'
            '<table class="volentra-application-table" '
            'aria-label="Application records with volunteer, opportunity, status, '
            'and last updated date">'
            "<thead><tr>"
            "<th scope=\"col\">Volunteer</th>"
            "<th scope=\"col\">Opportunity</th>"
            "<th scope=\"col\">Status</th>"
            "<th scope=\"col\">Last updated</th>"
            "</tr></thead>"
            f"<tbody>{application_table_rows}</tbody>"
            "</table></div>"
        ),
        unsafe_allow_html=True,
    )
else:
    st.info("No application records are available yet.")
