from datetime import datetime, timezone
import re
import sqlite3

import streamlit as st

from ai.matching_engine import recommend_opportunities
from backend.contribution_service import (
    submit_contribution,
    list_volunteer_contributions,
    ContributionAlreadyExistsError,
)
from database.db import get_connection, init_db
from ui.theme import (
    cause_badge_html,
    explanation_callout_html,
    inject_theme,
    match_badge_html,
    render_hero,
    render_feedback,
    render_sidebar_brand,
    skills_html,
    status_badge_html,
)

inject_theme()
render_sidebar_brand()

SKILL_OPTIONS = [
    "Community Outreach",
    "Fundraising & Grant Writing",
    "Teaching & Mentorship",
    "Event & Campaign Management",
    "Healthcare & First Aid",
    "Counseling & Social Work",
    "Field Survey & Research",
    "Environmental Conservation",
    "Logistics & Relief Distribution",
    "Public Speaking & Advocacy",
    "Content Writing & Translation",
    "Social Media & Communications",
    "Data Analysis & Impact Reporting",
    "Graphic & UI/UX Design",
    "Web & App Development",
]

CAUSE_OPTIONS = [
    "Education",
    "Environment",
    "Healthcare",
    "Community Development",
    "Animal Welfare",
    "Disaster Relief",
    "Technology",
]


def init_state():
    init_db()
    if "current_volunteer_id" not in st.session_state:
        st.session_state.current_volunteer_id = None


def parse_skills(selected_skills: list[str], custom_skills_raw: str) -> list[str]:
    """Merges multiselect skills and comma-separated custom skills without duplicates."""
    merged = list(selected_skills)
    seen = {s.casefold() for s in merged}
    for raw in custom_skills_raw.split(","):
        cleaned = raw.strip()
        if cleaned and cleaned.casefold() not in seen:
            merged.append(cleaned)
            seen.add(cleaned.casefold())
    return merged


def split_csv_field(raw_value: str | None) -> list[str]:
    if not raw_value:
        return []
    return [item.strip() for item in raw_value.split(",") if item.strip()]


def register_or_load_volunteer(
    name: str,
    email: str,
    skills: list[str],
    interests: list[str],
    location: str,
    availability: str,
) -> tuple[int, bool]:
    """Registers a new volunteer or loads an existing profile if email already exists."""
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT id FROM volunteers WHERE lower(email) = lower(?)",
            (email,),
        ).fetchone()
        if existing:
            return int(existing["id"]), False

        with conn:
            cursor = conn.execute(
                """
                INSERT INTO volunteers (name, email, skills, interests, location, availability)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    email,
                    ", ".join(skills),
                    ", ".join(interests),
                    location,
                    availability,
                ),
            )
            return int(cursor.lastrowid), True
    finally:
        conn.close()


def fetch_volunteer_by_id(volunteer_id: int) -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, name, email, skills, interests, location, availability
            FROM volunteers
            WHERE id = ?
            """,
            (volunteer_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "skills": split_csv_field(row["skills"]),
            "interests": split_csv_field(row["interests"]),
            "location": row["location"] or "",
            "availability": row["availability"] or "Flexible",
        }
    finally:
        conn.close()


def fetch_volunteer_by_email(email: str) -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id
            FROM volunteers
            WHERE lower(email) = lower(?)
            """,
            (email.strip(),),
        ).fetchone()

        if not row:
            return None

        return fetch_volunteer_by_id(int(row["id"]))
    finally:
        conn.close()


def update_volunteer_profile(
    volunteer_id: int,
    name: str,
    skills: list[str],
    interests: list[str],
    location: str,
    availability: str,
) -> None:
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                UPDATE volunteers
                SET name = ?,
                    skills = ?,
                    interests = ?,
                    location = ?,
                    availability = ?
                WHERE id = ?
                """,
                (
                    name.strip(),
                    ", ".join(skills),
                    ", ".join(interests),
                    location.strip(),
                    availability,
                    volunteer_id,
                ),
            )
    finally:
        conn.close()


def fetch_opportunities() -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                o.id,
                o.ngo_id,
                o.title,
                o.description,
                o.required_skills,
                o.location,
                o.availability,
                o.duration,
                o.volunteer_count,
                n.name AS ngo_name,
                n.cause AS cause
            FROM opportunities o
            JOIN ngos n ON o.ngo_id = n.id
            ORDER BY o.id DESC
            """
        ).fetchall()
        return [
            {
                "id": row["id"],
                "ngo_id": row["ngo_id"],
                "ngo_name": row["ngo_name"],
                "cause": row["cause"] or "",
                "title": row["title"],
                "description": row["description"] or "",
                "required_skills": split_csv_field(row["required_skills"]),
                "location": row["location"] or "",
                "availability": row["availability"] or "Flexible",
                "duration": row["duration"] or "",
                "volunteer_count": row["volunteer_count"] or 0,
            }
            for row in rows
        ]
    finally:
        conn.close()


def fetch_volunteer_applications(volunteer_id: int) -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                a.id,
                a.volunteer_id,
                a.opportunity_id,
                a.status,
                o.title AS opportunity_title,
                o.description,
                o.required_skills,
                o.location,
                o.availability,
                n.name AS ngo_name,
                n.email AS ngo_email,
                n.location AS ngo_location,
                n.cause AS cause
            FROM applications a
            JOIN opportunities o ON a.opportunity_id = o.id
            JOIN ngos n ON o.ngo_id = n.id
            WHERE a.volunteer_id = ?
            ORDER BY a.id DESC
            """,
            (volunteer_id,),
        ).fetchall()
        return [
            {
                "id": row["id"],
                "volunteer_id": row["volunteer_id"],
                "opportunity_id": row["opportunity_id"],
                "opportunity_title": row["opportunity_title"],
                "ngo_name": row["ngo_name"],
                "ngo_email": row["ngo_email"],
                "ngo_location": row["ngo_location"] or "",
                "status": row["status"],
                "opportunity": {
                    "id": row["opportunity_id"],
                    "title": row["opportunity_title"],
                    "description": row["description"] or "",
                    "required_skills": split_csv_field(row["required_skills"]),
                    "location": row["location"] or "",
                    "availability": row["availability"] or "Flexible",
                    "cause": row["cause"] or "",
                },
            }
            for row in rows
        ]
    finally:
        conn.close()


def submit_application(volunteer_id: int, opportunity_id: int) -> bool:
    """Inserts a Pending application and its metadata in the same transaction."""
    conn = get_connection()
    try:
        with conn:
            existing = conn.execute(
                """
                SELECT id FROM applications
                WHERE volunteer_id = ? AND opportunity_id = ?
                """,
                (volunteer_id, opportunity_id),
            ).fetchone()
            if existing:
                return False

            cursor = conn.execute(
                """
                INSERT INTO applications (volunteer_id, opportunity_id, status)
                VALUES (?, ?, 'Pending')
                """,
                (volunteer_id, opportunity_id),
            )
            application_id = int(cursor.lastrowid)
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                INSERT INTO application_metadata
                    (application_id, created_at, updated_at, notes)
                VALUES (?, ?, ?, NULL)
                """,
                (application_id, now, now),
            )
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


init_state()
render_hero(
    "Volunteer portal",
    "Share your strengths, discover meaningful local work, and track every application.",
)
volunteer_feedback = st.session_state.pop("volunteer_feedback", None)
if volunteer_feedback:
    render_feedback(*volunteer_feedback)

current_vol = None
if st.session_state.current_volunteer_id is not None:
    current_vol = fetch_volunteer_by_id(st.session_state.current_volunteer_id)
    if current_vol is None:
        st.session_state.current_volunteer_id = None

if current_vol is None:
    access_mode = st.radio(
        "Choose an option",
        ["Register as a new volunteer", "Access existing profile"],
        horizontal=True,
    )

    if access_mode == "Access existing profile":
        st.subheader("Access your volunteer profile")
        st.caption("Use the email address linked to your volunteer account.")

        with st.form("volunteer_access_form", border=True):
            email = st.text_input(
                "Registered email address",
                placeholder="you@example.com",
            )
            submitted = st.form_submit_button(
                "Access Profile",
                type="primary",
                width="stretch",
            )

            if submitted:
                email = email.strip()

                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                    render_feedback("error", "Enter a valid email address.")
                else:
                    volunteer = fetch_volunteer_by_email(email)

                    if volunteer is None:
                        render_feedback(
                            "error",
                            "No volunteer profile found with this email. Please register first.",
                        )
                    else:
                        st.session_state.current_volunteer_id = volunteer["id"]
                        st.session_state["volunteer_feedback"] = (
                            "success",
                            "Welcome back. Your volunteer profile is ready.",
                        )
                        st.rerun()

    else:
        st.subheader("Volunteer registration")
        st.caption(
            "Create a profile to find opportunities that match your skills and interests."
        )

        with st.form("volunteer_registration_form", border=True):
            c1, c2 = st.columns(2)
            name = c1.text_input("Full Name *")
            email = c2.text_input(
                "Email address *",
                placeholder="you@example.com",
            )
            location = c1.text_input(
                "City / Location *",
                placeholder="e.g., Bengaluru",
            )
            availability = c2.selectbox(
                "Availability *",
                ["Weekends", "Weekdays", "Flexible"],
            )

            s_col1, s_col2 = st.columns([3, 2])
            selected_skills = s_col1.multiselect(
                "Select Skills *",
                SKILL_OPTIONS,
            )
            custom_skills = s_col2.text_input(
                "Other Skills (comma-separated)",
                placeholder="e.g., Sign Language, Legal Aid, Photography",
            )

            interests = st.multiselect("Interests *", CAUSE_OPTIONS)

            submitted = st.form_submit_button(
                "Complete Registration",
                type="primary",
                width="stretch",
            )

            if submitted:
                all_skills = parse_skills(selected_skills, custom_skills)
                name = name.strip()
                email = email.strip()
                location = location.strip()

                if not name or not email or not location or not all_skills or not interests:
                    render_feedback("error", "Please complete all required fields.")

                elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                    render_feedback("error", "Enter a valid email address.")

                elif fetch_volunteer_by_email(email) is not None:
                    render_feedback(
                        "error",
                        "A profile with this email already exists. "
                        "Choose 'Access existing profile' instead.",
                    )

                else:
                    vol_id, is_new = register_or_load_volunteer(
                        name=name,
                        email=email,
                        skills=all_skills,
                        interests=interests,
                        location=location,
                        availability=availability,
                    )

                    st.session_state.current_volunteer_id = vol_id
                    st.session_state["volunteer_feedback"] = (
                        "success",
                        "Registration complete. Your volunteer profile is ready."
                        if is_new
                        else "Welcome back. Your volunteer profile is ready.",
                    )
                    st.rerun()

else:
    opportunities = fetch_opportunities()
    volunteer_applications = fetch_volunteer_applications(current_vol["id"])
    applied_opp_ids = {a["opportunity_id"] for a in volunteer_applications}
    recommendations = recommend_opportunities(
        current_vol,
        opportunities,
        top_n=max(len(opportunities), 1),
    )

    recommendations_by_id = {
    recommendation["opportunity_id"]: recommendation
    for recommendation in recommendations
}

    profile_col, edit_col, action_col = st.columns(
        [4, 1, 1],
        vertical_alignment="center",
    )

    with profile_col:
        st.subheader(current_vol["name"])
        st.caption(
            f"{current_vol['email']} · "
            f"{current_vol['location']} · "
            f"{current_vol['availability']}"
        )
        st.markdown(
            skills_html(current_vol["skills"]),
            unsafe_allow_html=True,
        )

    with edit_col:
        if st.button("Edit Profile"):
            st.session_state.edit_volunteer_profile = (
                not st.session_state.get("edit_volunteer_profile", False)
            )
            st.rerun()

    with action_col:
        if st.button("Sign out", type="primary"):
            st.session_state.current_volunteer_id = None
            st.session_state.edit_volunteer_profile = False
            st.session_state["volunteer_feedback"] = (
                "info",
                "You have signed out of the volunteer portal.",
            )
            st.rerun()

    if st.session_state.get("edit_volunteer_profile", False):
        with st.expander("Edit your volunteer profile", expanded=True):
            with st.form("edit_volunteer_profile_form", border=True):
                name = st.text_input(
                    "Full Name *",
                    value=current_vol["name"],
                )

                location = st.text_input(
                    "City / Location *",
                    value=current_vol["location"],
                )

                availability = st.selectbox(
                    "Availability *",
                    ["Weekends", "Weekdays", "Flexible"],
                    index=["Weekends", "Weekdays", "Flexible"].index(
                        current_vol["availability"]
                    ),
                )

                selected_skills = st.multiselect(
                    "Skills *",
                    SKILL_OPTIONS,
                    default=[
                        skill for skill in current_vol["skills"]
                        if skill in SKILL_OPTIONS
                    ],
                )

                custom_skills = st.text_input(
                    "Other Skills (comma-separated)",
                    value=", ".join(
                        skill for skill in current_vol["skills"]
                        if skill not in SKILL_OPTIONS
                    ),
                )

                interests = st.multiselect(
                    "Interests *",
                    CAUSE_OPTIONS,
                    default=current_vol["interests"],
                )

                submitted = st.form_submit_button(
                    "Save Changes",
                    type="primary",
                )

                if submitted:
                    all_skills = parse_skills(
                        selected_skills,
                        custom_skills,
                    )

                    name = name.strip()
                    location = location.strip()

                    if not name or not location or not all_skills or not interests:
                        render_feedback("error", "Please complete all required fields.")
                    else:
                        update_volunteer_profile(
                            volunteer_id=current_vol["id"],
                            name=name,
                            skills=all_skills,
                            interests=interests,
                            location=location,
                            availability=availability,
                        )

                        st.session_state.edit_volunteer_profile = False
                        st.session_state["volunteer_feedback"] = (
                            "success",
                            "Profile updated successfully.",
                        )
                        st.rerun()

    discovery_tab, applications_tab = st.tabs(
        ["Discover opportunities", "My applications"]
    )

    with discovery_tab:
        st.subheader("Available opportunities")
        if not opportunities:
            st.caption("No opportunities are currently open. Check back soon as partner NGOs publish new roles.")
        else:
            search_col, loc_col, avail_col, sort_col = st.columns([2, 1, 1, 1])
            keyword = search_col.text_input(
                "Search opportunities",
                placeholder="Search by title, NGO, or skill...",
                type="search",
            ).strip().casefold()

            locations = ["All"] + sorted(
                {o["location"] for o in opportunities if o["location"].casefold() != "remote"}
            )
            if any(o["location"].casefold() == "remote" for o in opportunities):
                locations.append("Remote")
            availabilities = ["All", "Weekends", "Weekdays", "Flexible"]

            chosen_loc = loc_col.selectbox("Location", locations)
            chosen_avail = avail_col.selectbox("Availability", availabilities)
            sort_by = sort_col.selectbox(
                "Sort by",
                ["Highest match", "Most openings", "Newest first"],
            )
            if chosen_loc != "All" and chosen_loc.casefold() != "remote":
                st.caption("Remote opportunities are also included in location results.")

            filtered_opps = []

            for opp in opportunities:
                if (
                    chosen_loc != "All"
                    and opp["location"].casefold() != chosen_loc.casefold()
                    and opp["location"].casefold() != "remote"
                ):
                    continue

                if (
                    chosen_avail != "All"
                    and opp["availability"] != chosen_avail
                    and opp["availability"] != "Flexible"
                ):
                    continue

                if keyword:
                    searchable_blob = " ".join([
                        opp["title"],
                        opp["ngo_name"],
                        opp["description"],
                        opp["location"],
                        opp["cause"],
                        " ".join(opp["required_skills"]),
                    ]).casefold()

                    if keyword not in searchable_blob:
                        continue


                recommendation = recommendations_by_id.get(opp["id"])

                if recommendation:
                    filtered_opps.append(
                        (opp["id"], recommendation, opp)
                    )


            if sort_by == "Highest match":
                filtered_opps.sort(
                    key=lambda x: x[1]["match_score"],
                    reverse=True,
                )
            elif sort_by == "Most openings":
                filtered_opps.sort(
                    key=lambda x: x[2]["volunteer_count"],
                    reverse=True,
                )
            elif sort_by == "Newest first":
                filtered_opps.sort(
                    key=lambda x: x[0],
                    reverse=True,
                )

            st.caption(
                f"{len(filtered_opps)} opportunities match your preferences."
            )

            if not filtered_opps:
                st.caption(
                    "Try changing your search or filters to see more opportunities."
                )
            else:
                for _, recommendation, opp in filtered_opps:
                    with st.container(border=True):
                        top_left, top_right = st.columns([4, 1])

                        with top_left:
                            st.markdown(f"#### {opp['title']}")
                            st.caption(
                                f"{opp['ngo_name']} · {opp['location']} · "
                                f"{opp['availability']} · Duration: {opp['duration']} · "
                                f"{opp['volunteer_count']} openings"
                            )
                            st.markdown(
                                cause_badge_html(opp["cause"]),
                                unsafe_allow_html=True,
                            )

                        with top_right:
                            st.markdown(
                                match_badge_html(recommendation["match_score"]),
                                unsafe_allow_html=True,
                            )

                        st.write(opp["description"])

                        st.markdown(
                            skills_html(opp["required_skills"]),
                            unsafe_allow_html=True,
                        )

                        st.markdown(
                            explanation_callout_html(recommendation["explanation"]),
                            unsafe_allow_html=True,
                        )

                        if opp["id"] in applied_opp_ids:
                            st.button(
                                "Applied",
                                key=f"applied_{opp['id']}",
                                disabled=True,
                            )
                        elif st.button(
                            "Apply",
                            key=f"apply_{opp['id']}",
                            type="primary",
                        ):
                            created = submit_application(
                                current_vol["id"],
                                opp["id"],
                            )

                            st.session_state["volunteer_feedback"] = (
                                (
                                    "success",
                                    "Application submitted. You can track it under My applications.",
                                )
                                if created
                                else (
                                    "warning",
                                    "You have already applied for this opportunity.",
                                )
                            )
                            st.rerun()

    with applications_tab:
        st.subheader("My applications")

        if not volunteer_applications:
            st.caption("You haven't applied to any opportunities yet.")

        else:
            st.caption(f"You have submitted {len(volunteer_applications)} application(s).")

            application_recommendations = recommend_opportunities(
                current_vol,
                [application["opportunity"] for application in volunteer_applications],
                top_n=max(len(volunteer_applications), 1),
            )
            application_recommendations_by_id = {
                recommendation["opportunity_id"]: recommendation
                for recommendation in application_recommendations
            }

            for application in volunteer_applications:
                recommendation = application_recommendations_by_id.get(
                    application["opportunity_id"]
                )

                with st.container(border=True):
                    st.markdown(f"#### {application['opportunity_title']}")
                    st.caption(
                        f"{application['ngo_name']} · "
                        f"{application['ngo_email']} · "
                        f"{application['ngo_location']}"
                    )

                    badges = (
                        '<div class="volentra-badges">'
                        f"{match_badge_html(recommendation['match_score']) if recommendation else ''}"
                        f"{status_badge_html(application['status'])}"
                        f"{cause_badge_html(application['opportunity']['cause'])}"
                        "</div>"
                    )
                    st.markdown(badges, unsafe_allow_html=True)

                    st.markdown(
                        skills_html(application["opportunity"]["required_skills"]),
                        unsafe_allow_html=True,
                    )

                    if recommendation:
                        st.markdown(
                            explanation_callout_html(recommendation["explanation"]),
                            unsafe_allow_html=True,
                        )

            st.divider()
            st.subheader("Record your contribution")

            contributions = list_volunteer_contributions(current_vol["id"])
            contribution_by_application = {
                item["application_id"]: item for item in contributions
            }

            accepted_applications = [
                application
                for application in volunteer_applications
                if application["status"] == "Accepted"
            ]

            if not accepted_applications:
                st.caption(
                    "You can record your contribution once an NGO accepts your application."
                )
            else:
                for application in accepted_applications:
                    application_id = application["id"]
                    existing = contribution_by_application.get(application_id)

                    with st.container(border=True):
                        st.markdown(
                            f"**{application['opportunity_title']}**"
                        )
                        st.caption(application["ngo_name"])

                        if existing:
                            st.markdown(
                                status_badge_html(existing["completion_status"]),
                                unsafe_allow_html=True,
                            )
                            st.write(
                                f"**Hours submitted:** {existing['hours_contributed']}"
                            )
                            st.write(
                                f"**Activity:** {existing['activity_description']}"
                            )

                            if existing["completed_at"]:
                                st.caption(
                                    f"Verified at: {existing['completed_at']}"
                                )

                        else:
                            with st.form(
                                f"contribution_form_{application_id}",
                                border=True,
                            ):
                                hours = st.number_input(
                                    "Hours contributed",
                                    min_value=0.5,
                                    max_value=1000.0,
                                    value=1.0,
                                    step=0.5,
                                    key=f"hours_{application_id}",
                                )

                                description = st.text_area(
                                    "Describe your volunteer activity",
                                    placeholder="Explain the work you completed...",
                                    key=f"description_{application_id}",
                                )

                                submitted = st.form_submit_button(
                                    "Submit Contribution",
                                    type="primary",
                                )

                                if submitted:
                                    try:
                                        submit_contribution(
                                            application_id=application_id,
                                            volunteer_id=current_vol["id"],
                                            hours_contributed=hours,
                                            activity_description=description,
                                        )
                                        st.session_state["volunteer_feedback"] = (
                                            "success",
                                            "Contribution submitted for NGO verification.",
                                        )
                                        st.rerun()

                                    except ContributionAlreadyExistsError as error:
                                        render_feedback("warning", str(error))

                                    except ValueError as error:
                                        render_feedback("error", str(error))