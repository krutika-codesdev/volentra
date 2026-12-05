import re

import streamlit as st
import pandas as pd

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
    if "ngos" not in st.session_state:
        st.session_state.ngos = []
    if "opportunities" not in st.session_state:
        st.session_state.opportunities = []
    if "applications" not in st.session_state:
        st.session_state.applications = []
    if "current_ngo" not in st.session_state:
        st.session_state.current_ngo = None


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


init_state()

st.title("NGO Portal")
st.caption("Register your organization and publish volunteer opportunities.")

current_ngo = st.session_state.current_ngo
opportunities = st.session_state.opportunities
applications = st.session_state.applications

if current_ngo is None:
    st.subheader("NGO profile registration")
    with st.form("ngo_profile_form"):
        c1, c2 = st.columns(2)
        ngo_name = c1.text_input("Organization Name *")
        contact_email = c2.text_input("Official email *", placeholder="name@organization.org")
        ngo_location = c1.text_input("City / Location *", placeholder="e.g., Bengaluru")
        primary_cause = c2.selectbox("Primary Cause *", CAUSE_OPTIONS)
        ngo_description = st.text_area("Organization Mission & Description *")

        reg_submitted = st.form_submit_button("Save NGO Profile", type="primary")
        if reg_submitted:
            ngo_name = ngo_name.strip()
            contact_email = contact_email.strip()
            ngo_location = ngo_location.strip()
            ngo_description = ngo_description.strip()
            if not ngo_name or not contact_email or not ngo_location or not ngo_description:
                st.error("Please complete all required fields.")
            elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact_email):
                st.error("Enter a valid official email address.")
            else:
                new_ngo = {
                    "id": f"N-{201 + len(st.session_state.ngos)}",
                    "name": ngo_name,
                    "cause": primary_cause,
                    "location": ngo_location,
                    "contact_email": contact_email,
                    "description": ngo_description,
                }
                st.session_state.ngos.append(new_ngo)
                st.session_state.current_ngo = new_ngo
                st.rerun()

else:
    header_col, action_col = st.columns([5, 1], vertical_alignment="center")
    with header_col:
        st.subheader(current_ngo["name"])
        st.caption(
            f"{current_ngo['cause']} · {current_ngo['location']} · {current_ngo['contact_email']}"
        )
    with action_col:
        if st.button("Sign out"):
            st.session_state.current_ngo = None
            st.rerun()

    ngo_opps = [o for o in opportunities if o["ngo_name"] == current_ngo["name"]]
    ngo_opp_ids = {o["id"] for o in ngo_opps}
    ngo_applications = [a for a in applications if a["opportunity_id"] in ngo_opp_ids]
    pending_applications = sum(a.get("status", "Submitted") == "Submitted" for a in ngo_applications)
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
                    st.session_state.opportunities.append(
                        {
                            "id": f"OPP-{301 + len(opportunities)}",
                            "ngo_name": current_ngo["name"],
                            "cause": current_ngo["cause"],
                            "title": title,
                            "description": description,
                            "required_skills": all_required_skills,
                            "location": location,
                            "availability": availability,
                            "duration": duration,
                            "volunteer_count": int(volunteer_count),
                        }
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
                        "ID": o["id"],
                        "Title": o["title"],
                        "Required Skills": ", ".join(o["required_skills"]),
                        "Location": o["location"],
                        "Availability": o["availability"],
                        "Duration": o["duration"],
                        "Volunteer Count": o["volunteer_count"],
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
                    opportunity_applications = [
                        a for a in ngo_applications
                        if a["opportunity_id"] == opportunity["id"]
                    ]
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
                                        f"Current status: {application.get('status', 'Submitted')}"
                                    )
                                    with status_col.form(
                                        f"review_{opportunity['id']}_{application['volunteer_id']}"
                                    ):
                                        updated_status = st.selectbox(
                                            "Application status",
                                            ["Submitted", "In Review", "Accepted", "Declined"],
                                            index=[
                                                "Submitted",
                                                "In Review",
                                                "Accepted",
                                                "Declined",
                                            ].index(application.get("status", "Submitted")),
                                            key=f"status_{opportunity['id']}_{application['volunteer_id']}",
                                        )
                                        if st.form_submit_button("Save status"):
                                            application["status"] = updated_status
                                            st.rerun()