import pytest

from ai.matching_engine import recommend_opportunities


@pytest.fixture
def volunteer():
    return {
        "id": 1,
        "skills": "Python, Teaching, Communication",
        "interests": "Education, Children",
        "location": "Bengaluru",
        "availability": "Weekends",
    }


def test_remote_opportunity_matches_any_location(volunteer):
    opportunities = [{
        "id": 101,
        "title": "Remote Teaching",
        "required_skills": "Teaching",
        "location": "Remote",
        "availability": "Weekends",
    }]

    result = recommend_opportunities(volunteer, opportunities)[0]

    assert result["location_compatibility"] == 100.0


def test_flexible_opportunity_matches_any_availability(volunteer):
    opportunities = [{
        "id": 102,
        "title": "Flexible Volunteer",
        "required_skills": "Teaching",
        "location": "Bengaluru",
        "availability": "Flexible",
    }]

    result = recommend_opportunities(volunteer, opportunities)[0]

    assert result["availability_compatibility"] == 100.0


def test_interest_matches_ngo_cause(volunteer):
    volunteer["skills"] = "Python"
    volunteer["interests"] = "Animal Welfare"

    opportunities = [
        {
            "id": 201,
            "title": "Volunteer Assistant",
            "required_skills": "Python",
            "ngo_cause": "Animal Welfare",
            "location": "Bengaluru",
            "availability": "Weekends",
        },
        {
            "id": 202,
            "title": "Volunteer Assistant",
            "required_skills": "Python",
            "ngo_cause": "Sports Education",
            "location": "Bengaluru",
            "availability": "Weekends",
        },
    ]

    results = recommend_opportunities(volunteer, opportunities)

    assert results[0]["id"] == 201
    assert results[0]["text_similarity"] > results[1]["text_similarity"]


def test_nested_ngo_cause(volunteer):
    volunteer["interests"] = "Animal Welfare"

    opportunities = [{
        "id": 203,
        "title": "Animal Care Volunteer",
        "ngo": {"cause": "Animal Welfare"},
        "location": "Bengaluru",
        "availability": "Weekends",
    }]

    results = recommend_opportunities(volunteer, opportunities)

    assert results[0]["text_similarity"] > 0


def test_empty_inputs(volunteer):
    assert recommend_opportunities({}, []) == []
    assert recommend_opportunities(volunteer, []) == []
    assert recommend_opportunities(volunteer, None) == []
    assert recommend_opportunities(None, []) == []
    assert recommend_opportunities(volunteer, [
        {"id": 1, "title": "Volunteer"}
    ], top_n=0) == []


def test_missing_profile_information():
    results = recommend_opportunities(
        {"id": 7},
        [{"id": 301, "title": "Community Helper"}],
    )

    assert len(results) == 1
    assert results[0]["location_compatibility"] == 50.0
    assert results[0]["availability_compatibility"] == 50.0


def test_highest_matching_opportunity_ranks_first(volunteer):
    opportunities = [
        {
            "id": 401,
            "title": "Marketing Volunteer",
            "description": "Promote events and campaigns",
            "required_skills": "Marketing, Design",
            "location": "Mysuru",
            "availability": "Weekdays",
        },
        {
            "id": 402,
            "title": "Teaching Assistant",
            "description": "Teach children basic computer skills",
            "required_skills": "Teaching, Communication, Python",
            "location": "Bengaluru",
            "availability": "Weekends",
        },
    ]

    results = recommend_opportunities(volunteer, opportunities, top_n=2)

    assert results[0]["id"] == 402
    assert results[0]["match_score"] >= results[1]["match_score"]
    assert results[0]["rank"] == 1
    assert results[1]["rank"] == 2


def test_top_n_limits_results(volunteer):
    opportunities = [
        {"id": 1, "title": "Teaching"},
        {"id": 2, "title": "Marketing"},
        {"id": 3, "title": "Technology"},
    ]

    results = recommend_opportunities(volunteer, opportunities, top_n=2)

    assert len(results) == 2


def test_match_percentage_is_similarity_score(volunteer):
    opportunities = [{
        "id": 501,
        "title": "Teaching Assistant",
        "required_skills": "Teaching, Python",
        "location": "Bengaluru",
        "availability": "Weekends",
    }]

    result = recommend_opportunities(volunteer, opportunities)[0]

    assert 0 <= result["match_percentage"] <= 100
    assert result["match_percentage"] == result["match_score"]