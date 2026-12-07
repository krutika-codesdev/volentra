from backend.contribution_service import (
    list_ngo_contributions,
    mark_contribution_completed,
    ContributionNotFoundError,
)

import re

import pandas as pd
import streamlit as st

from backend.application_service import (
    ALLOWED_STATUS_TRANSITIONS,
    APPLICATION_STATUSES,
    ApplicationNotFoundError,
    ApplicationStatus,
    update_application_status as service_update_application_status,
)
from database.db import get_connection, init_db

st.set_page_config(
    page_title="NGO Portal | Volentra",
    page_icon=":material/apartment:",
    layout="wide",
)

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
    if "current_ngo_id" not in st.session_state:
        st.session_state.current_ngo_id = None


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


def compute_match_score(volunteer: dict, opportunity: dict) -> int:
    """Calculates a 0-100 match percentage using skills, cause, location, and availability."""
    vol_skills = {s.casefold() for s in volunteer["skills"]}
    req_skills = {s.casefold() for s in opportunity["required_skills"]}
    skill_score = (len(vol_skills & req_skills) / len(req_skills)) * 50 if req_skills else 25
    interest_score = 20 if opportunity.get("cause") in volunteer["interests"] else 0
    location_score = 15 if (
        opportunity["location"].casefold() == volunteer["location"].casefold()
        or opportunity["location"].casefold() == "remote"
    ) else 0
    avail_score = 15 if (
        opportunity["availability"] == volunteer["availability"]
        or opportunity["availability"] == "Flexible"
    ) else 0
    return min(100, round(skill_score + interest_score + location_score + avail_score))


def register_or_load_ngo(
    name: str,
    email: str,
    location: str,
    cause: str,
    mission_description: str,
) -> tuple[int, bool]:
    """Registers a new NGO or loads an existing profile if email already exists."""
    conn = get_connection()
    try:
        existing = conn.execute(
            "SELECT id FROM ngos WHERE lower(email) = lower(?)",
            (email,),
        ).fetchone()
        if existing:
            return int(existing["id"]), False

        with conn:
            cursor = conn.execute(
                """
                INSERT INTO ngos (name, email, location, cause, mission_description)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, email, location, cause, mission_description),
            )
            return int(cursor.lastrowid), True
    finally:
        conn.close()


def fetch_ngo_by_id(ngo_id: int) -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id, name, email, location, cause, mission_description
            FROM ngos
            WHERE id = ?
            """,
            (ngo_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "name": row["name"],
            "contact_email": row["email"],
            "location": row["location"] or "",
            "cause": row["cause"] or "",
            "description": row["mission_description"] or "",
        }
    finally:
        conn.close()


def fetch_ngo_by_email(email: str) -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT id
            FROM ngos
            WHERE lower(email) = lower(?)
            """,
            (email.strip(),),
        ).fetchone()

        if not row:
            return None

        return fetch_ngo_by_id(int(row["id"]))
    finally:
        conn.close()

def update_ngo_profile(
    ngo_id: int,
    name: str,
    location: str,
    cause: str,
    mission_description: str,
) -> None:
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                UPDATE ngos
                SET name = ?,
                    location = ?,
                    cause = ?,
                    mission_description = ?
                WHERE id = ?
                """,
                (
                    name.strip(),
                    location.strip(),
                    cause,
                    mission_description.strip(),
                    ngo_id,
                ),
            )
    finally:
        conn.close()

def create_opportunity(
    ngo_id: int,
    title: str,
    description: str,
    required_skills: list[str],
    location: str,
    availability: str,
    duration: str,
    volunteer_count: int,
) -> int:
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO opportunities (
                    ngo_id,
                    title,
                    description,
                    required_skills,
                    location,
                    availability,
                    duration,
                    volunteer_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ngo_id,
                    title,
                    description,
                    ", ".join(required_skills),
                    location,
                    availability,
                    duration,
                    volunteer_count,
                ),
            )
            return int(cursor.lastrowid)
    finally:
        conn.close()


def fetch_ngo_opportunities(ngo_id: int, ngo_cause: str) -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                id,
                ngo_id,
                title,
                description,
                required_skills,
                location,
                availability,
                duration,
                volunteer_count
            FROM opportunities
            WHERE ngo_id = ?
            ORDER BY id DESC
            """,
            (ngo_id,),
        ).fetchall()
        return [
            {
                "id": row["id"],
                "ngo_id": row["ngo_id"],
                "cause": ngo_cause,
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


def fetch_ngo_applications(ngo_id: int, ngo_cause: str) -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                a.id,
                a.volunteer_id,
                a.opportunity_id,
                a.status,
                v.name AS volunteer_name,
                v.email AS volunteer_email,
                v.skills AS volunteer_skills,
                v.interests AS volunteer_interests,
                v.location AS volunteer_location,
                v.availability AS volunteer_availability,
                o.required_skills,
                o.location AS opp_location,
                o.availability AS opp_availability
            FROM applications a
            JOIN opportunities o ON a.opportunity_id = o.id
            JOIN volunteers v ON a.volunteer_id = v.id
            WHERE o.ngo_id = ?
            ORDER BY a.id DESC
            """,
            (ngo_id,),
        ).fetchall()

        results = []
        for row in rows:
            vol_profile = {
                "skills": split_csv_field(row["volunteer_skills"]),
                "interests": split_csv_field(row["volunteer_interests"]),
                "location": row["volunteer_location"] or "",
                "availability": row["volunteer_availability"] or "Flexible",
            }
            opp_profile = {
                "required_skills": split_csv_field(row["required_skills"]),
                "location": row["opp_location"] or "",
                "availability": row["opp_availability"] or "Flexible",
                "cause": ngo_cause,
            }
            results.append(
                {
                    "id": row["id"],
                    "volunteer_id": row["volunteer_id"],
                    "opportunity_id": row["opportunity_id"],
                    "volunteer_name": row["volunteer_name"],
                    "volunteer_email": row["volunteer_email"],
                    "status": row["status"],
                    "match_score": compute_match_score(vol_profile, opp_profile),
                }
            )
        return results
    finally:
        conn.close()


def get_allowed_status_choices(current_status: str) -> list[str]:
    """Returns allowed target statuses in canonical order, always including current_status."""
    try:
        status_enum = ApplicationStatus(current_status)
        allowed_set = {s.value for s in ALLOWED_STATUS_TRANSITIONS.get(status_enum, set())}
        allowed_set.add(current_status)
        ordered = [s for s in APPLICATION_STATUSES if s in allowed_set]
        return ordered if current_status in ordered else [current_status, *ordered]
    except ValueError:
        choices = list(APPLICATION_STATUSES)
        return choices if current_status in choices else [current_status, *choices]


init_state()

st.title("NGO Portal")
st.caption("Register your organization and publish volunteer opportunities.")

current_ngo = None
if st.session_state.current_ngo_id is not None:
    current_ngo = fetch_ngo_by_id(st.session_state.current_ngo_id)
    if current_ngo is None:
        st.session_state.current_ngo_id = None

if current_ngo is None:
    access_mode = st.radio(
        "Choose an option",
        ["Register a new NGO", "Access existing NGO profile"],
        horizontal=True,
    )

    if access_mode == "Access existing NGO profile":
        st.subheader("Access your NGO profile")

        with st.form("ngo_access_form"):
            email = st.text_input(
                "Registered official email",
                placeholder="name@organization.org",
            )

            submitted = st.form_submit_button(
                "Access NGO Profile",
                type="primary",
            )

            if submitted:
                email = email.strip()

                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                    st.error("Enter a valid official email address.")
                else:
                    ngo = fetch_ngo_by_email(email)

                    if ngo is None:
                        st.error(
                            "No NGO profile found with this email. "
                            "Please register first."
                        )
                    else:
                        st.session_state.current_ngo_id = ngo["id"]
                        st.rerun()

    else:
        st.subheader("NGO profile registration")

        with st.form("ngo_profile_form"):
            c1, c2 = st.columns(2)

            ngo_name = c1.text_input("Organization Name *")
            contact_email = c2.text_input(
                "Official email *",
                placeholder="name@organization.org",
            )

            ngo_location = c1.text_input(
                "City / Location *",
                placeholder="e.g., Bengaluru",
            )

            primary_cause = c2.selectbox(
                "Primary Cause *",
                CAUSE_OPTIONS,
            )

            ngo_description = st.text_area(
                "Organization Mission & Description *"
            )

            reg_submitted = st.form_submit_button(
                "Save NGO Profile",
                type="primary",
            )

            if reg_submitted:
                ngo_name = ngo_name.strip()
                contact_email = contact_email.strip()
                ngo_location = ngo_location.strip()
                ngo_description = ngo_description.strip()

                if (
                    not ngo_name
                    or not contact_email
                    or not ngo_location
                    or not ngo_description
                ):
                    st.error("Please complete all required fields.")

                elif not re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    contact_email,
                ):
                    st.error("Enter a valid official email address.")

                elif fetch_ngo_by_email(contact_email) is not None:
                    st.error(
                        "An NGO profile with this email already exists. "
                        "Choose 'Access existing NGO profile' instead."
                    )

                else:
                    ngo_id, _ = register_or_load_ngo(
                        name=ngo_name,
                        email=contact_email,
                        location=ngo_location,
                        cause=primary_cause,
                        mission_description=ngo_description,
                    )

                    st.session_state.current_ngo_id = ngo_id
                    st.rerun()

else:
    header_col, edit_col, action_col = st.columns(
        [4, 1, 1],
        vertical_alignment="center",
    )

    with header_col:
        st.subheader(current_ngo["name"])
        st.caption(
            f"{current_ngo['cause']} · "
            f"{current_ngo['location']} · "
            f"{current_ngo['contact_email']}"
        )

    with edit_col:
        if st.button("Edit Profile"):
            st.session_state.edit_ngo_profile = (
                not st.session_state.get("edit_ngo_profile", False)
            )
            st.rerun()

    with action_col:
        if st.button("Sign out"):
            st.session_state.current_ngo_id = None
            st.session_state.edit_ngo_profile = False
            st.rerun()


    if st.session_state.get("edit_ngo_profile", False):
        with st.expander("Edit your NGO profile", expanded=True):
            with st.form("edit_ngo_profile_form"):
                name = st.text_input(
                    "Organization Name *",
                    value=current_ngo["name"],
                )

                location = st.text_input(
                    "City / Location *",
                    value=current_ngo["location"],
                )

                cause = st.selectbox(
                    "Primary Cause *",
                    CAUSE_OPTIONS,
                    index=(
                        CAUSE_OPTIONS.index(current_ngo["cause"])
                        if current_ngo["cause"] in CAUSE_OPTIONS
                        else 0
                    ),
                )

                mission_description = st.text_area(
                    "Organization Mission & Description *",
                    value=current_ngo["description"],
                )

                submitted = st.form_submit_button(
                    "Save Changes",
                    type="primary",
                )

            if submitted:
                name = name.strip()
                location = location.strip()
                mission_description = mission_description.strip()

                if not name or not location or not mission_description:
                    st.error("Please complete all required fields.")
                else:
                    update_ngo_profile(
                        ngo_id=current_ngo["id"],
                        name=name,
                        location=location,
                        cause=cause,
                        mission_description=mission_description,
                    )

                    st.session_state.edit_ngo_profile = False
                    st.success("NGO profile updated successfully.")
                    st.rerun()

    ngo_opps = fetch_ngo_opportunities(current_ngo["id"], current_ngo["cause"])
    ngo_applications = fetch_ngo_applications(current_ngo["id"], current_ngo["cause"])
    pending_applications = sum(a["status"] == "Pending" for a in ngo_applications)
    metric_col1, metric_col2, metric_col3 = st.columns(3)
    metric_col1.metric("Published opportunities", len(ngo_opps))
    metric_col2.metric("Applications received", len(ngo_applications))
    metric_col3.metric("Awaiting review", pending_applications)

    tab_create, tab_listings = st.tabs(["Post an opportunity", "Published opportunities"])

    with tab_create:
        st.subheader("Create a volunteer opportunity")
        with st.form("create_opportunity_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            title = c1.text_input("Opportunity Title *", placeholder="e.g., Weekend Literacy & Mentorship Lead")
            location = c2.text_input("Location *", placeholder="e.g., Bengaluru or Remote")

            c3, c4, c5 = st.columns(3)
            availability = c3.selectbox("Availability *", ["Weekends", "Weekdays", "Flexible"])
            duration = c4.text_input("Duration *", placeholder="e.g., 4 weeks, 3 months")
            volunteer_count = c5.number_input("Volunteer Count *", min_value=1, max_value=500, value=3)

            s_col1, s_col2 = st.columns([3, 2])
            selected_skills = s_col1.multiselect("Required Skills *", SKILL_OPTIONS)
            custom_skills = s_col2.text_input(
                "Additional Required Skills (comma-separated)",
                placeholder="e.g., Sign Language, Legal Aid, Photography",
            )

            description = st.text_area("Description *", placeholder="Describe role responsibilities and impact...")

            submitted = st.form_submit_button("Publish Opportunity", type="primary")
            if submitted:
                all_required_skills = parse_skills(selected_skills, custom_skills)
                title = title.strip()
                description = description.strip()
                location = location.strip()
                duration = duration.strip()
                if not title or not description or not all_required_skills or not location or not duration:
                    st.error("Please complete all required fields.")
                else:
                    create_opportunity(
                        ngo_id=current_ngo["id"],
                        title=title,
                        description=description,
                        required_skills=all_required_skills,
                        location=location,
                        availability=availability,
                        duration=duration,
                        volunteer_count=int(volunteer_count),
                    )
                    st.success(f"Published '{title}'.")
                    st.rerun()

    with tab_listings:
        if not ngo_opps:
            st.caption("No opportunities published yet.")
        else:
            search_ngo = st.text_input(
                "Search published opportunities",
                placeholder="Filter by title, location, or skill...",
                type="search",
            ).strip().casefold()

            filtered_ngo_opps = [
                o for o in ngo_opps
                if not search_ngo
                or search_ngo in (
                    f"{o['title']} {o['description']} {o['location']} "
                    f"{' '.join(o['required_skills'])}"
                ).casefold()
            ]

            if not filtered_ngo_opps:
                st.caption("No published opportunities match your search.")
            else:
                st.caption(f"Showing {len(filtered_ngo_opps)} of {len(ngo_opps)} opportunities.")
                formatted_rows = [
                    {
                        "ID": f"OPP-{300 + o['id']}",
                        "Title": o["title"],
                        "Required Skills": ", ".join(o["required_skills"]),
                        "Location": o["location"],
                        "Availability": o["availability"],
                        "Duration": o["duration"],
                        "Volunteers Needed": o["volunteer_count"],
                        "Applications": sum(
                            a["opportunity_id"] == o["id"] for a in ngo_applications
                        ),
                    }
                    for o in filtered_ngo_opps
                ]
                st.dataframe(
                    pd.DataFrame(formatted_rows),
                    hide_index=True,
                    alt="Published opportunities with locations, requirements, and application counts",
                )

                for opportunity in filtered_ngo_opps:
                    opportunity_applications = sorted(
                        [
                            a for a in ngo_applications
                            if a["opportunity_id"] == opportunity["id"]
                        ],
                        key=lambda x: x["match_score"],
                        reverse=True,
                    )
                    with st.expander(
                        f"{opportunity['title']} · {len(opportunity_applications)} applications"
                    ):
                        if not opportunity_applications:
                            st.caption("No applications received yet.")
                        else:
                            for application in opportunity_applications:
                                with st.container(border=True):
                                    applicant_col, status_col = st.columns(
                                        [3, 2],
                                        vertical_alignment="center",
                                    )
                                    applicant_col.markdown(
                                        f"**{application['volunteer_name']}** · "
                                        f"{application['match_score']}% match"
                                    )

                                    applicant_col.caption(
                                        f"Email: {application['volunteer_email']}"
                                    )

                                    current_status = application["status"]
                                    if current_status not in APPLICATION_STATUSES:
                                        current_status = ApplicationStatus.PENDING.value
                                    allowed_choices = get_allowed_status_choices(
                                        current_status
                                    )
                                    has_transitions = len(allowed_choices) > 1
                                    applicant_col.caption(
                                        f"Status: {current_status}"
                                        + ("" if has_transitions else " (final)")
                                    )
                                    with status_col.form(
                                        f"review_{opportunity['id']}_{application['id']}"
                                    ):
                                        updated_status = st.selectbox(
                                            "Application status",
                                            allowed_choices,
                                            index=allowed_choices.index(current_status),
                                            disabled=not has_transitions,
                                            key=f"status_{opportunity['id']}_{application['id']}",
                                        )
                                        if st.form_submit_button(
                                            "Save status",
                                            disabled=not has_transitions,
                                        ):
                                            try:
                                                service_update_application_status(
                                                    str(application["id"]),
                                                    updated_status,
                                                )
                                            except (
                                                ApplicationNotFoundError,
                                                ValueError,
                                            ) as exc:
                                                st.error(str(exc))
                                            else:
                                                st.rerun()
    st.divider()
    st.subheader("Contribution Review")

    ngo_contributions = list_ngo_contributions(current_ngo["id"])

    if not ngo_contributions:
        st.info("No volunteer contributions have been submitted yet.")
    else:
        pending_contributions = [
            item for item in ngo_contributions
            if item["completion_status"] == "Pending"
        ]

        completed_contributions = [
            item for item in ngo_contributions
            if item["completion_status"] == "Completed"
        ]

        metric1, metric2 = st.columns(2)
        metric1.metric("Awaiting verification", len(pending_contributions))
        metric2.metric("Verified contributions", len(completed_contributions))

        for contribution in ngo_contributions:
            with st.container(border=True):
                st.markdown(f"**{contribution['opportunity_title']}**")
                st.write(f"Volunteer: {contribution['volunteer_name']}")
                st.caption(f"Email: {contribution['volunteer_email']}")
                st.write(
                    f"Hours contributed: {contribution['hours_contributed']}"
                )
                st.write(
                    f"Activity: {contribution['activity_description']}"
                )
                st.write(
                    f"Status: **{contribution['completion_status']}**"
                )

                if contribution["completion_status"] == "Pending":
                    if st.button(
                        "Verify and Mark Completed",
                        key=f"verify_{contribution['contribution_id']}",
                        type="primary",
                    ):
                        try:
                            mark_contribution_completed(
                                contribution["contribution_id"],
                                current_ngo["id"],
                            )
                        except ContributionNotFoundError as error:
                            st.error(str(error))
                        else:
                            st.success("Contribution verified successfully.")
                            st.rerun()

                elif contribution["completed_at"]:
                    st.caption(
                        f"Verified at: {contribution['completed_at']}"
                    )
