
"""
Volentra - AI Volunteer Opportunity Matching Engine

Uses TF-IDF and cosine similarity to recommend NGO opportunities
based on volunteer skills, interests, location and availability.
"""

import re
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _get_text(value: Any) -> str:
    """Convert strings, lists or other values into searchable text."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return " ".join(str(item) for item in value)
    return str(value).strip()


def _get_field(data: dict, *names: str) -> str:
    """Read a field using the first available column name."""
    for name in names:
        value = data.get(name)
        if value is not None and str(value).strip():
            return _get_text(value)
    return ""


def _tokens(value: str) -> set:
    """Normalize text into comparable words."""
    return set(re.findall(r"[a-z0-9]+", value.lower()))


def _compatibility(first: str, second: str) -> float:
    """Calculate simple word-overlap compatibility."""
    if not first or not second:
        return 0.5  # Neutral when information is missing

    first_words = _tokens(first)
    second_words = _tokens(second)

    if not first_words or not second_words:
        return 0.5

    return len(first_words & second_words) / len(first_words | second_words)


def recommend_opportunities(
    volunteer: dict,
    opportunities,
    top_n: int = 5
) -> list:
    """
    Rank NGO opportunities for a volunteer.

    Scoring:
        70% - TF-IDF text similarity
        15% - Location compatibility
        15% - Availability compatibility

    Returns a ranked list of recommendation dictionaries.
    """

    if not volunteer:
        raise ValueError("Volunteer profile cannot be empty.")

    if opportunities is None:
        return []

    if hasattr(opportunities, "to_dict"):
        opportunities = opportunities.to_dict("records")
    else:
        opportunities = list(opportunities)

    if not opportunities:
        return []

    volunteer_text = " ".join([
        _get_field(volunteer, "skills"),
        _get_field(volunteer, "interests")
    ]).strip()

    opportunity_texts = []

    for opportunity in opportunities:
        text = " ".join([
            _get_field(opportunity, "title"),
            _get_field(opportunity, "description"),
            _get_field(
                opportunity,
                "required_skills",
                "skills"
            )
        ]).strip()

        opportunity_texts.append(text)

    documents = [volunteer_text] + opportunity_texts

    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2)
    )

    try:
        tfidf_matrix = vectorizer.fit_transform(documents)

        similarities = cosine_similarity(
            tfidf_matrix[0:1],
            tfidf_matrix[1:]
        ).flatten()

    except ValueError:
        similarities = [0.0] * len(opportunities)

    results = []

    volunteer_location = _get_field(volunteer, "location")
    volunteer_availability = _get_field(
        volunteer, "availability"
    )

    for index, opportunity in enumerate(opportunities):

        location = _get_field(opportunity, "location")
        availability = _get_field(
            opportunity, "availability"
        )

        text_score = float(similarities[index])

        location_score = _compatibility(
            volunteer_location, location
        )

        availability_score = _compatibility(
            volunteer_availability, availability
        )

        final_score = (
            text_score * 0.70
            + location_score * 0.15
            + availability_score * 0.15
        )

        match_percentage = round(final_score * 100, 2)

        reasons = []

        if text_score >= 0.25:
            reasons.append(
                "Your skills and interests match the opportunity."
            )

        if location_score > 0.5:
            reasons.append("Your location is compatible.")

        if availability_score > 0.5:
            reasons.append("Your availability is compatible.")

        if not reasons:
            reasons.append(
                "Some profile details match this opportunity."
            )

        results.append({
            "id": opportunity.get("id"),
            "opportunity_id": opportunity.get("id"),
            "title": _get_field(opportunity, "title"),
            "match_score": match_percentage,
            "match_percentage": match_percentage,
            "text_similarity": round(text_score * 100, 2),
            "location_compatibility": round(
                location_score * 100, 2
            ),
            "availability_compatibility": round(
                availability_score * 100, 2
            ),
            "explanation": " ".join(reasons)
        })

    results.sort(
        key=lambda item: item["match_score"],
        reverse=True
    )

    for rank, result in enumerate(
        results[:max(0, top_n)], start=1
    ):
        result["rank"] = rank

    return results[:max(0, top_n)]


# Convenient alias for other modules
match_opportunities = recommend_opportunities
