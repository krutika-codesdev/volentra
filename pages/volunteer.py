from datetime import datetime, timezone
import re
import sqlite3

import streamlit as st

from database.db import get_connection, init_db

st.set_page_config(
    page_title="Volunteer Portal | Volentra",
    page_icon=":material/volunteer_activism:",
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
                "status": row["status"],
                "opportunity": {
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


init_state()

st.title("Volunteer Portal")
st.caption("Complete your volunteer profile to discover matched opportunities and apply.")

current_vol = None
if st.session_state.current_volunteer_id is not None:
    current_vol = fetch_volunteer_by_id(st.session_state.current_volunteer_id)
    if current_vol is None:
        st.session_state.current_volunteer_id = None

if current_vol is None:
    st.subheader("Volunteer registration")
    with st.form("volunteer_registration_form"):
        c1, c2 = st.columns(2)
        name = c1.text_input("Full Name *")
        email = c2.text_input("Email address *", placeholder="you@example.com")
        location = c1.text_input("City / Location *", placeholder="e.g., Bengaluru")
        availability = c2.selectbox("Availability *", ["Weekends", "Weekdays", "Flexible"])

        s_col1, s_col2 = st.columns([3, 2])
        selected_skills = s_col1.multiselect("Select Skills *", SKILL_OPTIONS)
        custom_skills = s_col2.text_input(
            "Other Skills (comma-separated)",
            placeholder="e.g., Sign Language, Legal Aid, Photography",
        )

        interests = st.multiselect("Interests *", CAUSE_OPTIONS)

        submitted = st.form_submit_button("Complete Registration", type="primary")
        if submitted:
            all_skills = parse_skills(selected_skills, custom_skills)
            name = name.strip()
            email = email.strip()
            location = location.strip()
            if not name or not email or not location or not all_skills or not interests:
                st.error("Please complete all required fields.")
            elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                st.error("Enter a valid email address.")
            else:
                vol_id, _ = register_or_load_volunteer(
                    name=name,
                    email=email,
                    skills=all_skills,
                    interests=interests,
                    location=location,
                    availability=availability,
                )
                st.session_state.current_volunteer_id = vol_id
                st.rerun()

else:
    opportunities = fetch_opportunities()
    volunteer_applications = fetch_volunteer_applications(current_vol["id"])
    applied_opp_ids = {a["opportunity_id"] for a in volunteer_applications}

    profile_col, action_col = st.columns([5, 1], vertical_alignment="center")
    with profile_col:
        st.subheader(current_vol["name"])
        st.caption(
            f"{current_vol['email']} · {current_vol['location']} · {current_vol['availability']}"
        )
        st.caption("Skills: " + ", ".join(current_vol["skills"]))
    with action_col:
        if st.button("Reset profile"):
            st.session_state.current_volunteer_id = None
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
                    searchable_blob = " ".join(
                        [
                            opp["title"],
                            opp["ngo_name"],
                            opp["description"],
                            opp["location"],
                            opp["cause"],
                            " ".join(opp["required_skills"]),
                        ]
                    ).casefold()
                    if keyword not in searchable_blob:
                        continue
                filtered_opps.append((opp["id"], compute_match_score(current_vol, opp), opp))

            if sort_by == "Highest match":
                filtered_opps.sort(key=lambda x: x[1], reverse=True)
            elif sort_by == "Most openings":
                filtered_opps.sort(key=lambda x: x[2]["volunteer_count"], reverse=True)
            elif sort_by == "Newest first":
                filtered_opps.sort(key=lambda x: x[0], reverse=True)

            st.caption(f"{len(filtered_opps)} opportunities match your preferences.")
            if not filtered_opps:
                st.caption("Try changing your search or filters to see more opportunities.")
            else:
                for _, score, opp in filtered_opps:
                    with st.container(border=True):
                        top_left, top_right = st.columns([4, 1])
                        with top_left:
                            st.markdown(f"#### {opp['title']}")
                            st.caption(
                                f"{opp['ngo_name']} · {opp['location']} · {opp['availability']} · "
                                f"Duration: {opp['duration']} · {opp['volunteer_count']} openings"
                            )
                        with top_right:
                            st.metric("Match score", f"{score}%")

                        st.write(opp["description"])
                        st.caption("Required skills: " + ", ".join(opp["required_skills"]))

                        if opp["id"] in applied_opp_ids:
                            st.button("Applied", key=f"applied_{opp['id']}", disabled=True)
                        elif st.button("Apply", key=f"apply_{opp['id']}", type="primary"):
                            created = submit_application(current_vol["id"], opp["id"])
                            if not created:
                                st.warning("You have already applied for this opportunity.")
                            st.rerun()

    with applications_tab:
        st.subheader("My applications")
        if not volunteer_applications:
            st.caption("You haven't applied to any opportunities yet.")
        else:
            st.caption(f"You have submitted {len(volunteer_applications)} application(s).")
            application_rows = [
                {
                    "Opportunity": application["opportunity_title"],
                    "Organization": application["ngo_name"],
                    "Match score": f"{compute_match_score(current_vol, application['opportunity'])}%",
                    "Status": application["status"],
                }
                for application in volunteer_applications
            ]
            st.dataframe(
                application_rows,
                hide_index=True,
                alt="Your volunteer applications and their current review status",
            )