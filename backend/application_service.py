"""In-memory application workflow helpers.

The service deliberately has no database dependency yet. Its public functions
use explicit inputs and return ``Application`` records so persistence can be
added behind the same workflow later.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from typing import Final
from uuid import uuid4


class ApplicationStatus(str, Enum):
    """Supported statuses for a volunteer application."""

    PENDING = "Pending"
    ACCEPTED = "Accepted"
    REJECTED = "Rejected"


APPLICATION_STATUSES: Final[tuple[str, ...]] = tuple(
    status.value for status in ApplicationStatus
)

# Accepted and rejected applications may be reopened as pending, but one
# terminal decision cannot be changed directly into the other.
ALLOWED_STATUS_TRANSITIONS: Final[
    dict[ApplicationStatus, frozenset[ApplicationStatus]]
] = {
    ApplicationStatus.PENDING: frozenset(
        {
            ApplicationStatus.PENDING,
            ApplicationStatus.ACCEPTED,
            ApplicationStatus.REJECTED,
        }
    ),
    ApplicationStatus.ACCEPTED: frozenset(
        {ApplicationStatus.ACCEPTED, ApplicationStatus.PENDING}
    ),
    ApplicationStatus.REJECTED: frozenset(
        {ApplicationStatus.REJECTED, ApplicationStatus.PENDING}
    ),
}


@dataclass(frozen=True)
class Application:
    """A volunteer's application to an opportunity."""

    application_id: str
    opportunity_id: str
    opportunity_title: str
    volunteer_name: str
    volunteer_email: str
    status: ApplicationStatus
    created_at: datetime
    updated_at: datetime
    notes: str | None = None


class ApplicationNotFoundError(LookupError):
    """Raised when an operation references an unknown application."""


_APPLICATIONS: dict[str, Application] = {}


def _normalize_status(status: ApplicationStatus | str) -> ApplicationStatus:
    """Return a supported status enum, raising ``ValueError`` otherwise."""
    try:
        return (
            status
            if isinstance(status, ApplicationStatus)
            else ApplicationStatus(status)
        )
    except (TypeError, ValueError) as error:
        choices = ", ".join(APPLICATION_STATUSES)
        raise ValueError(
            f"Invalid application status; expected one of: {choices}."
        ) from error


def _required_text(value: str, field_name: str) -> str:
    """Validate and normalize a required text field."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required.")
    return value.strip()


def list_applications(
    status: ApplicationStatus | str | None = None,
    opportunity_id: str | None = None,
) -> list[Application]:
    """List applications, optionally filtering by status and opportunity ID."""
    normalized_status = _normalize_status(status) if status is not None else None
    if opportunity_id is not None and not isinstance(opportunity_id, str):
        raise ValueError("opportunity_id must be a string.")

    return [
        application
        for application in _APPLICATIONS.values()
        if (normalized_status is None or application.status == normalized_status)
        and (opportunity_id is None or application.opportunity_id == opportunity_id)
    ]


def submit_application(
    opportunity_id: str,
    opportunity_title: str,
    volunteer_name: str,
    volunteer_email: str,
    notes: str | None = None,
) -> Application:
    """Create and store a new application with ``Pending`` status.

    Required text fields are stripped of surrounding whitespace. The email is
    checked for a basic address shape; stricter validation can be added by the
    eventual UI or persistence layer.
    """
    normalized_opportunity_id = _required_text(opportunity_id, "opportunity_id")
    normalized_opportunity_title = _required_text(
        opportunity_title, "opportunity_title"
    )
    normalized_volunteer_name = _required_text(volunteer_name, "volunteer_name")
    normalized_volunteer_email = _required_text(
        volunteer_email, "volunteer_email"
    )
    if normalized_volunteer_email.count("@") != 1:
        raise ValueError("volunteer_email must be a valid email address.")
    email_local_part, email_domain = normalized_volunteer_email.split("@")
    if not email_local_part or not email_domain or "." not in email_domain:
        raise ValueError("volunteer_email must be a valid email address.")
    if notes is not None and not isinstance(notes, str):
        raise ValueError("notes must be a string or None.")

    now = datetime.now(timezone.utc)
    application = Application(
        application_id=str(uuid4()),
        opportunity_id=normalized_opportunity_id,
        opportunity_title=normalized_opportunity_title,
        volunteer_name=normalized_volunteer_name,
        volunteer_email=normalized_volunteer_email,
        status=ApplicationStatus.PENDING,
        created_at=now,
        updated_at=now,
        notes=(notes.strip() or None) if notes is not None else None,
    )
    _APPLICATIONS[application.application_id] = application
    return application


def update_application_status(
    application_id: str,
    status: ApplicationStatus | str,
) -> Application:
    """Change an application's status when the transition is allowed.

    Repeating the current status is a no-op. Unknown IDs raise
    ``ApplicationNotFoundError`` and unsupported transitions raise
    ``ValueError``.
    """
    normalized_id = _required_text(application_id, "application_id")
    normalized_status = _normalize_status(status)
    try:
        application = _APPLICATIONS[normalized_id]
    except KeyError as error:
        raise ApplicationNotFoundError(
            f"No application found with ID {normalized_id!r}."
        ) from error

    if normalized_status not in ALLOWED_STATUS_TRANSITIONS[application.status]:
        raise ValueError(
            f"Cannot change application status from {application.status.value} "
            f"to {normalized_status.value}."
        )
    if normalized_status == application.status:
        return application

    updated_application = replace(
        application,
        status=normalized_status,
        updated_at=datetime.now(timezone.utc),
    )
    _APPLICATIONS[normalized_id] = updated_application
    return updated_application


def seed_sample_applications() -> list[Application]:
    """Add and return three stable sample records, without duplicating them.

    The seed includes one application in each status for dashboard counts and
    workflow experimentation. Calling this helper repeatedly is safe.
    """
    samples = (
        Application(
            application_id="sample-application-001",
            opportunity_id="sample-opportunity-001",
            opportunity_title="Community Garden Volunteer",
            volunteer_name="Avery Morgan",
            volunteer_email="avery.morgan@example.org",
            status=ApplicationStatus.PENDING,
            created_at=datetime(2025, 1, 15, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 15, tzinfo=timezone.utc),
            notes="Available on weekends.",
        ),
        Application(
            application_id="sample-application-002",
            opportunity_id="sample-opportunity-002",
            opportunity_title="Youth Mentoring Program",
            volunteer_name="Jordan Lee",
            volunteer_email="jordan.lee@example.org",
            status=ApplicationStatus.ACCEPTED,
            created_at=datetime(2025, 1, 16, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 17, tzinfo=timezone.utc),
        ),
        Application(
            application_id="sample-application-003",
            opportunity_id="sample-opportunity-001",
            opportunity_title="Community Garden Volunteer",
            volunteer_name="Riley Patel",
            volunteer_email="riley.patel@example.org",
            status=ApplicationStatus.REJECTED,
            created_at=datetime(2025, 1, 18, tzinfo=timezone.utc),
            updated_at=datetime(2025, 1, 19, tzinfo=timezone.utc),
            notes="Schedule did not match the opportunity.",
        ),
    )
    for application in samples:
        _APPLICATIONS.setdefault(application.application_id, application)
    return [_APPLICATIONS[application.application_id] for application in samples]
