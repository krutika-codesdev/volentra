"""
Volentra - AI Volunteer Opportunity Matching Engine

Uses TF-IDF and cosine similarity to recommend NGO opportunities
based on volunteer skills and interests, including the NGO's cause.

Location and availability compatibility are included in the score.

IMPORTANT:
match_percentage is a weighted similarity score, NOT the probability
that a volunteer is suitable for an opportunity.
"""

import re
from collections.abc import Mapping
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _read_value(data: Any, key: str) -> Any:
    """Read a value from a dictionary or a row-like object."""
    if data is None:
        return None

    if isinstance(data, Mapping):
        return data.get(key)

    # Also supports row-like objects that allow key indexing.
    try:
        return data[key]
    except (KeyError, IndexError, TypeError):
        return None


def _get_text(value: Any) -> str:
    """Convert strings, lists or other values into searchable text."""
    if value is None:
        return ""

    if isinstance(value, (list, tuple, set)):
        return " ".join(str(item) for item in value if item is not None)

    return str(value).strip()


def _get_field(data: Any, *names: str) -> str:
    """Read the first available non-empty field."""
    for name in names:
        value = _read_value(data, name)

        if value is not None and _get_text(value).strip():
            return _get_text(value)

    return ""


def _get_ngo_cause(opportunity: Any) -> str:
    """Get the NGO cause from common joined or nested record formats."""
    cause = _get_field(
        opportunity,
        "cause",
        "ngo_cause",
        "organization_cause",
        "cause_name",
    )

    if cause:
        return cause

    # Support records where NGO details are nested.
    for key in ("ngo", "organization"):
        ngo_data = _read_value(opportunity, key)
        cause = _get_field(ngo_data, "cause", "ngo_cause", "cause_name")

        if cause:
            return cause

    return ""


def _tokens(value: str) -> set:
    """Normalize text into comparable words."""
    return set(re.findall(r"[a-z0-9]+", value.lower()))


def _compatibility(first: str, second: str) -> float:
    """Calculate word-overlap compatibility using Jaccard similarity."""
    if not first or not second:
        return 0.5  # Neutral score when information is missing.

    first_words = _tokens(first)
    second_words = _tokens(second)

    if not first_words or not second_words:
        return 0.5

    return len(first_words & second_words) / len(first_words | second_words)


def _location_compatibility(
    volunteer_location: str,
    opportunity_location: str,
) -> float:
    """Remote opportunities are compatible with every volunteer location."""
    if re.search(r"\bremote\b", opportunity_location, re.IGNORECASE):
        return 1.0

    return _compatibility(volunteer_location, opportunity_location)


def _availability_compatibility(
    volunteer_availability: str,
    opportunity_availability: str,
) -> float:
    """Flexible opportunities are compatible with every availability."""
    if re.search(r"\bflexible\b", opportunity_availability, re.IGNORECASE):
        return 1.0

    return _compatibility(
        volunteer_availability,
        opportunity_availability,
    )


def recommend_opportunities(
    volunteer: dict,
    opportunities,
    top_n: int = 5,
) -> list:
    """
    Rank NGO opportunities for a volunteer.

    Scoring:
        70% - TF-IDF text similarity (skills, interests and NGO cause)
        15% - Location compatibility
        15% - Availability compatibility

    match_percentage is a similarity score based on this weighting formula.
    It is not a probability of suitability.

    Accepts opportunity dictionaries, iterable records, and pandas DataFrames.
    Returns a ranked list of recommendation dictionaries.
    """

    if not volunteer:
        return []

    if opportunities is None or top_n <= 0:
        return []

    # Support pandas DataFrames.
    if hasattr(opportunities, "to_dict") and callable(opportunities.to_dict):
        opportunities = opportunities.to_dict("records")
    elif isinstance(opportunities, Mapping):
        opportunities = [opportunities]
    else:
        try:
            opportunities = list(opportunities)
        except TypeError:
            return []

    if not opportunities:
        return []

    volunteer_text = " ".join([
        _get_field(volunteer, "skills"),
        _get_field(volunteer, "interests", "interest"),
    ]).strip()

    opportunity_texts = []

    for opportunity in opportunities:
        text = " ".join([
            _get_field(opportunity, "title"),
            _get_field(opportunity, "description"),
            _get_field(opportunity, "required_skills", "skills"),
            _get_ngo_cause(opportunity),
        ]).strip()

        opportunity_texts.append(text)

    documents = [volunteer_text] + opportunity_texts

    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
    )

    try:
        tfidf_matrix = vectorizer.fit_transform(documents)
        similarities = cosine_similarity(
            tfidf_matrix[0:1],
            tfidf_matrix[1:],
        ).flatten()
    except ValueError:
        # Handles cases where every searchable field is empty.
        similarities = [0.0] * len(opportunities)

    volunteer_location = _get_field(volunteer, "location")
    volunteer_availability = _get_field(volunteer, "availability")

    results = []

    for index, opportunity in enumerate(opportunities):
        location = _get_field(opportunity, "location")
        availability = _get_field(opportunity, "availability")

        text_score = float(similarities[index])

        location_score = _location_compatibility(
            volunteer_location,
            location,
        )

        availability_score = _availability_compatibility(
            volunteer_availability,
            availability,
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

        if re.search(r"\bremote\b", location, re.IGNORECASE):
            reasons.append("This is a remote opportunity.")
        elif location_score > 0.5:
            reasons.append("Your location is compatible.")

        if re.search(r"\bflexible\b", availability, re.IGNORECASE):
            reasons.append("The opportunity has flexible availability.")
        elif availability_score > 0.5:
            reasons.append("Your availability is compatible.")

        if not reasons:
            reasons.append(
                "Some profile details match this opportunity."
            )

        opportunity_id = _read_value(opportunity, "id")

        results.append({
            "id": opportunity_id,
            "opportunity_id": opportunity_id,
            "title": _get_field(opportunity, "title"),
            "match_score": match_percentage,
            "match_percentage": match_percentage,
            "text_similarity": round(text_score * 100, 2),
            "location_compatibility": round(location_score * 100, 2),
            "availability_compatibility": round(
                availability_score * 100, 2
            ),
            "explanation": " ".join(reasons),
        })

    results.sort(
        key=lambda item: item["match_score"],
        reverse=True,
    )

    results = results[:top_n]

    for rank, result in enumerate(results, start=1):
        result["rank"] = rank

    return results


# Convenient alias for other modules.
match_opportunities = recommend_opportunities