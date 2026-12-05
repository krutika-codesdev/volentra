import re

import streamlit as st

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
    if "volunteers" not in st.session_state:
        st.session_state.volunteers = []
    if "opportunities" not in st.session_state:
        st.session_state.opportunities = []
    if "applications" not in st.session_state:
        st.session_state.applications = []
    if "current_volunteer" not in st.session_state:
        st.session_state.current_volunteer = None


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


def compute_match_score(volunteer: dict, opportunity: dict) -> int:
    req_skills = {s.casefold() for s in opportunity["required_skills"]}
    vol_skills = {s.casefold() for s in volunteer["skills"]}
    matched_skills = req_skills.intersection(vol_skills)

    skill_score = (len(matched_skills) / len(req_skills)) * 50 if req_skills else 25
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

current_vol = st.session_state.current_volunteer
opportunities = st.session_state.opportunities
applications = st.session_state.applications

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
                new_vol = {
                    "id": f"V-{101 + len(st.session_state.volunteers)}",
                    "name": name,
                    "email": email,
                    "location": location,
                    "skills": all_skills,
                    "interests": interests,
                    "availability": availability,
                }
                st.session_state.volunteers.append(new_vol)
                st.session_state.current_volunteer = new_vol
                st.rerun()

else:
    profile_col, action_col = st.columns([5, 1], vertical_alignment="center")
    with profile_col:
        st.subheader(current_vol["name"])
        st.caption(
            f"{current_vol['email']} · {current_vol['location']} · {current_vol['availability']}"
        )
        st.caption("Skills: " + ", ".join(current_vol["skills"]))
    with action_col:
        if st.button("Sign out"):
            st.session_state.current_volunteer = None
            st.rerun()

    volunteer_applications = [
        application
        for application in applications
        if application["volunteer_id"] == current_vol["id"]
    ]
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
            for idx, opp in enumerate(opportunities):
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
                filtered_opps.append((idx, compute_match_score(current_vol, opp), opp))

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

                        already_applied = any(
                            a["opportunity_id"] == opp["id"] for a in volunteer_applications
                        )
                        if already_applied:
                            st.button("Applied", key=f"applied_{opp['id']}", disabled=True)
                        elif st.button("Apply", key=f"apply_{opp['id']}", type="primary"):
                            st.session_state.applications.append(
                                {
                                    "volunteer_id": current_vol["id"],
                                    "volunteer_name": current_vol["name"],
                                    "opportunity_id": opp["id"],
                                    "opportunity_title": opp["title"],
                                    "ngo_name": opp["ngo_name"],
                                    "match_score": score,
                                    "status": "Submitted",
                                }
                            )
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
                    "Match score": f"{application['match_score']}%",
                    "Status": application.get("status", "Submitted"),
                }
                for application in volunteer_applications
            ]
            st.dataframe(
                application_rows,
                hide_index=True,
                alt="Your submitted volunteer applications and their current review status",
            )