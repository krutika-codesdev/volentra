"""Branded entry point and navigation for the Volentra civic-tech platform."""

import streamlit as st

from database.db import get_connection, init_db
from ui.theme import inject_theme, render_hero, render_kpi, render_sidebar_brand

st.set_page_config(
    layout="wide",
)


def render_home() -> None:
    init_db()

    connection = get_connection()
    try:
        impact = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM opportunities) AS opportunities,
                (SELECT COUNT(*) FROM ngos) AS ngos,
                (SELECT COUNT(*) FROM volunteers) AS volunteers,
                COALESCE(
                    (
                        SELECT SUM(hours_contributed)
                        FROM contributions
                        WHERE completion_status = 'Completed'
                    ),
                    0
                ) AS completed_hours
            """
        ).fetchone()
    finally:
        connection.close()

    inject_theme()
    render_sidebar_brand()
    render_hero(
        "Local action. Lasting impact.",
        "Volentra brings volunteers and community organizations together through thoughtful, AI-assisted opportunity matching.",
        eyebrow="A civic-tech platform for people-powered change",
    )

    with st.grid(4, gap="small", wrap=False):
        for label, value in (
            ("Published opportunities", impact["opportunities"]),
            ("Partner NGOs", impact["ngos"]),
            ("Registered volunteers", impact["volunteers"]),
            ("Volunteer hours completed", f"{impact['completed_hours']:,.1f}"),
        ):
            render_kpi(label, value)

    st.header("Choose your portal", icon=":material/volunteer_activism:")
    portal_cards = (
        (
            "Volunteer portal",
            "Build your profile, explore recommended opportunities, and follow your applications.",
            volunteer_page,
            ":material/volunteer_activism:",
            "Open volunteer portal",
        ),
        (
            "NGO portal",
            "Share volunteer roles and review applicants with AI-powered match insights.",
            ngo_page,
            ":material/apartment:",
            "Open NGO portal",
        ),
        (
            "Impact dashboard",
            "Track community participation, completed work, and application progress.",
            dashboard_page,
            ":material/analytics:",
            "Open impact dashboard",
        ),
    )
    for column, (title, description, page, icon, link_label) in zip(
        st.columns(3, gap="medium", vertical_alignment="top"),
        portal_cards,
    ):
        with column:
            with st.container(border=True, height="stretch"):
                st.subheader(title, icon=icon)
                st.write(description)
                st.space("stretch")
                st.page_link(page, label=link_label, width="stretch")

    st.header("How AI matching works", icon=":material/auto_awesome:")
    steps = (
        (
            "1. Share your profile",
            "Skills, interests, location, and availability give the matching engine useful context.",
        ),
        (
            "2. Compare opportunities",
            "TF-IDF text similarity compares profiles with role details, required skills, and the NGO cause.",
        ),
        (
            "3. Explore explained matches",
            "Recommendations weigh text fit, location, and availability, then show a score with a plain-language reason.",
        ),
    )
    for column, (title, description) in zip(st.columns(3), steps):
        with column:
            with st.container(border=True, height="stretch"):
                st.markdown(f"**{title}**")
                st.write(description)

    st.caption(
        "Match scores are weighted similarity indicators, not probabilities or guarantees of suitability."
    )


home_page = st.Page(
    render_home,
    title="Home",
    icon=":material/home:",
    default=True,
    help="See live Volentra impact metrics and choose a portal to find or support local opportunities.",
)
volunteer_page = st.Page(
    "pages/volunteer.py",
    title="Volunteer portal",
    icon=":material/volunteer_activism:",
    url_path="volunteer",
    help="Discover AI-matched opportunities, apply, and track your volunteer applications.",
)
ngo_page = st.Page(
    "pages/ngo.py",
    title="NGO portal",
    icon=":material/apartment:",
    url_path="ngo",
    help="Publish volunteer opportunities and review applicants with match explanations.",
)
dashboard_page = st.Page(
    "pages/dashboard.py",
    title="Impact dashboard",
    icon=":material/analytics:",
    url_path="dashboard",
    help="Review volunteer participation, application progress, and completed community impact.",
)

navigation = st.navigation(
    [home_page, volunteer_page, ngo_page, dashboard_page],
    position="sidebar",
)
navigation.run()
