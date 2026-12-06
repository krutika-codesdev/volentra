"""SQLite-backed application workflow helpers."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Final

from database import db


class ApplicationStatus(str, Enum):
    """Supported statuses for a volunteer application."""

    PENDING = "Pending"
    ACCEPTED = "Accepted"
    REJECTED = "Rejected"


APPLICATION_STATUSES: Final[tuple[str, ...]] = tuple(
    status.value for status in ApplicationStatus
)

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


class OpportunityNotFoundError(LookupError):
    """Raised when an application references an unknown opportunity."""


class ApplicationAlreadyExistsError(ValueError):
    """Raised when a volunteer has already applied to an opportunity."""


# The applications table has no timestamp or notes columns. Keep this optional
# display metadata for the current process without treating it as persisted data.
_APPLICATION_METADATA: dict[
    tuple[Path, int], tuple[datetime, datetime, str | None]
] = {}
_INITIALIZED_DATABASES: set[Path] = set()


def _ensure_database_initialized() -> None:
    """Initialize the configured database once, and again if its file is removed."""
    database_path = Path(db.DB_PATH).resolve()
    if database_path not in _INITIALIZED_DATABASES or not database_path.exists():
        db.init_db()
        _INITIALIZED_DATABASES.add(database_path)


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


def _normalize_id(value: str, field_name: str) -> int:
    """Convert a positive SQLite row ID supplied through the string API."""
    normalized_value = _required_text(value, field_name)
    try:
        database_id = int(normalized_value)
    except ValueError as error:
        raise ValueError(f"{field_name} must be a positive integer ID.") from error
    if database_id <= 0:
        raise ValueError(f"{field_name} must be a positive integer ID.")
    return database_id


def _application_row(
    connection: sqlite3.Connection,
    application_id: int,
) -> sqlite3.Row | None:
    """Fetch an application together with its related volunteer and opportunity."""
    return connection.execute(
        """
        SELECT
            applications.id AS application_id,
            applications.opportunity_id,
            opportunities.title AS opportunity_title,
            volunteers.name AS volunteer_name,
            volunteers.email AS volunteer_email,
            applications.status
        FROM applications
        JOIN volunteers ON volunteers.id = applications.volunteer_id
        JOIN opportunities ON opportunities.id = applications.opportunity_id
        WHERE applications.id = ?
        """,
        (application_id,),
    ).fetchone()


def _to_application(row: sqlite3.Row) -> Application:
    """Convert a joined SQLite row to the service's public record type."""
    database_path = Path(db.DB_PATH).resolve()
    application_id = int(row["application_id"])
    metadata_key = (database_path, application_id)
    if metadata_key not in _APPLICATION_METADATA:
        now = datetime.now(timezone.utc)
        _APPLICATION_METADATA[metadata_key] = (now, now, None)
    created_at, updated_at, notes = _APPLICATION_METADATA[metadata_key]
    return Application(
        application_id=str(application_id),
        opportunity_id=str(row["opportunity_id"]),
        opportunity_title=row["opportunity_title"],
        volunteer_name=row["volunteer_name"],
        volunteer_email=row["volunteer_email"],
        status=_normalize_status(row["status"]),
        created_at=created_at,
        updated_at=updated_at,
        notes=notes,
    )


def _validate_email(email: str) -> str:
    """Validate and normalize the volunteer email address."""
    normalized_email = _required_text(email, "volunteer_email")
    if normalized_email.count("@") != 1:
        raise ValueError("volunteer_email must be a valid email address.")
    email_local_part, email_domain = normalized_email.split("@")
    if not email_local_part or not email_domain or "." not in email_domain:
        raise ValueError("volunteer_email must be a valid email address.")
    return normalized_email


def list_applications(
    status: ApplicationStatus | str | None = None,
    opportunity_id: str | None = None,
) -> list[Application]:
    """List applications, optionally filtering by status and opportunity ID."""
    normalized_status = _normalize_status(status) if status is not None else None
    normalized_opportunity_id = (
        _normalize_id(opportunity_id, "opportunity_id")
        if opportunity_id is not None
        else None
    )
    _ensure_database_initialized()

    conditions: list[str] = []
    parameters: list[str | int] = []
    if normalized_status is not None:
        conditions.append("applications.status = ?")
        parameters.append(normalized_status.value)
    if normalized_opportunity_id is not None:
        conditions.append("applications.opportunity_id = ?")
        parameters.append(normalized_opportunity_id)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    connection = db.get_connection()
    try:
        rows = connection.execute(
            f"""
            SELECT
                applications.id AS application_id,
                applications.opportunity_id,
                opportunities.title AS opportunity_title,
                volunteers.name AS volunteer_name,
                volunteers.email AS volunteer_email,
                applications.status
            FROM applications
            JOIN volunteers ON volunteers.id = applications.volunteer_id
            JOIN opportunities ON opportunities.id = applications.opportunity_id
            {where_clause}
            ORDER BY applications.id
            """,
            parameters,
        ).fetchall()
        return [_to_application(row) for row in rows]
    finally:
        connection.close()


def submit_application(
    opportunity_id: str,
    opportunity_title: str,
    volunteer_name: str,
    volunteer_email: str,
    notes: str | None = None,
) -> Application:
    """Persist a volunteer's application with ``Pending`` status.

    The opportunity must already exist. A volunteer record is created from the
    supplied name and email if that email is not present in the database.
    """
    normalized_opportunity_id = _normalize_id(opportunity_id, "opportunity_id")
    normalized_opportunity_title = _required_text(
        opportunity_title, "opportunity_title"
    )
    normalized_volunteer_name = _required_text(volunteer_name, "volunteer_name")
    normalized_volunteer_email = _validate_email(volunteer_email)
    if notes is not None and not isinstance(notes, str):
        raise ValueError("notes must be a string or None.")

    _ensure_database_initialized()
    connection = db.get_connection()
    try:
        with connection:
            opportunity = connection.execute(
                "SELECT title FROM opportunities WHERE id = ?",
                (normalized_opportunity_id,),
            ).fetchone()
            if opportunity is None:
                raise OpportunityNotFoundError(
                    f"No opportunity found with ID "
                    f"{normalized_opportunity_id!r}."
                )
            if opportunity["title"] != normalized_opportunity_title:
                raise ValueError(
                    "opportunity_title does not match the selected opportunity."
                )

            connection.execute(
                "INSERT OR IGNORE INTO volunteers (name, email) VALUES (?, ?)",
                (normalized_volunteer_name, normalized_volunteer_email),
            )
            volunteer = connection.execute(
                "SELECT id FROM volunteers WHERE email = ?",
                (normalized_volunteer_email,),
            ).fetchone()
            if volunteer is None:
                raise RuntimeError("The volunteer record could not be created.")

            existing_application = connection.execute(
                """
                SELECT id FROM applications
                WHERE volunteer_id = ? AND opportunity_id = ?
                """,
                (volunteer["id"], normalized_opportunity_id),
            ).fetchone()
            if existing_application is not None:
                raise ApplicationAlreadyExistsError(
                    "This volunteer has already applied to this opportunity."
                )

            try:
                cursor = connection.execute(
                    """
                    INSERT INTO applications (volunteer_id, opportunity_id, status)
                    VALUES (?, ?, ?)
                    """,
                    (
                        volunteer["id"],
                        normalized_opportunity_id,
                        ApplicationStatus.PENDING.value,
                    ),
                )
            except sqlite3.IntegrityError as error:
                existing_application = connection.execute(
                    """
                    SELECT id FROM applications
                    WHERE volunteer_id = ? AND opportunity_id = ?
                    """,
                    (volunteer["id"], normalized_opportunity_id),
                ).fetchone()
                if existing_application is None:
                    raise
                raise ApplicationAlreadyExistsError(
                    "This volunteer has already applied to this opportunity."
                ) from error

            now = datetime.now(timezone.utc)
            application_id = int(cursor.lastrowid)
            _APPLICATION_METADATA[
                (Path(db.DB_PATH).resolve(), application_id)
            ] = (
                now,
                now,
                (notes.strip() or None) if notes is not None else None,
            )
            row = _application_row(connection, application_id)
            if row is None:
                raise RuntimeError("The application record could not be loaded.")
            return _to_application(row)
    finally:
        connection.close()


def update_application_status(
    application_id: str,
    status: ApplicationStatus | str,
) -> Application:
    """Persist a status change when the transition is allowed."""
    normalized_id = _normalize_id(application_id, "application_id")
    normalized_status = _normalize_status(status)
    _ensure_database_initialized()

    connection = db.get_connection()
    try:
        with connection:
            row = _application_row(connection, normalized_id)
            if row is None:
                raise ApplicationNotFoundError(
                    f"No application found with ID {normalized_id!r}."
                )
            application = _to_application(row)
            if normalized_status not in ALLOWED_STATUS_TRANSITIONS[application.status]:
                raise ValueError(
                    f"Cannot change application status from "
                    f"{application.status.value} to {normalized_status.value}."
                )
            if normalized_status == application.status:
                return application

            connection.execute(
                "UPDATE applications SET status = ? WHERE id = ?",
                (normalized_status.value, normalized_id),
            )
            updated_at = datetime.now(timezone.utc)
            metadata_key = (Path(db.DB_PATH).resolve(), normalized_id)
            _APPLICATION_METADATA[metadata_key] = (
                application.created_at,
                updated_at,
                application.notes,
            )
            updated_row = _application_row(connection, normalized_id)
            if updated_row is None:
                raise RuntimeError("The updated application could not be loaded.")
            return _to_application(updated_row)
    finally:
        connection.close()


def _get_or_create_volunteer(
    connection: sqlite3.Connection,
    name: str,
    email: str,
) -> sqlite3.Row:
    """Return a volunteer row, inserting the stable sample identity if needed."""
    connection.execute(
        "INSERT OR IGNORE INTO volunteers (name, email) VALUES (?, ?)",
        (name, email),
    )
    volunteer = connection.execute(
        "SELECT id, name, email FROM volunteers WHERE email = ?",
        (email,),
    ).fetchone()
    if volunteer is None:
        raise RuntimeError("The sample volunteer record could not be created.")
    return volunteer


def seed_sample_applications() -> list[Application]:
    """Seed related sample records and applications without duplicating them."""
    samples = (
        {
            "volunteer_name": "Avery Morgan",
            "volunteer_email": "avery.morgan@example.org",
            "opportunity_title": "Community Garden Volunteer",
            "status": ApplicationStatus.PENDING,
            "created_at": datetime(2025, 1, 15, tzinfo=timezone.utc),
            "updated_at": datetime(2025, 1, 15, tzinfo=timezone.utc),
            "notes": "Available on weekends.",
        },
        {
            "volunteer_name": "Jordan Lee",
            "volunteer_email": "jordan.lee@example.org",
            "opportunity_title": "Youth Mentoring Program",
            "status": ApplicationStatus.ACCEPTED,
            "created_at": datetime(2025, 1, 16, tzinfo=timezone.utc),
            "updated_at": datetime(2025, 1, 17, tzinfo=timezone.utc),
            "notes": None,
        },
        {
            "volunteer_name": "Riley Patel",
            "volunteer_email": "riley.patel@example.org",
            "opportunity_title": "Community Garden Volunteer",
            "status": ApplicationStatus.REJECTED,
            "created_at": datetime(2025, 1, 18, tzinfo=timezone.utc),
            "updated_at": datetime(2025, 1, 19, tzinfo=timezone.utc),
            "notes": "Schedule did not match the opportunity.",
        },
    )
    _ensure_database_initialized()

    connection = db.get_connection()
    applications: list[Application] = []
    try:
        with connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO ngos (name, email, cause, mission_description)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "Volentra Sample NGO",
                    "volentra-sample@example.org",
                    "Community support",
                    "Sample organization for application workflow examples.",
                ),
            )
            ngo = connection.execute(
                "SELECT id FROM ngos WHERE email = ?",
                ("volentra-sample@example.org",),
            ).fetchone()
            if ngo is None:
                raise RuntimeError("The sample NGO record could not be created.")

            opportunity_ids: dict[str, int] = {}
            for title in {sample["opportunity_title"] for sample in samples}:
                opportunity = connection.execute(
                    "SELECT id FROM opportunities WHERE ngo_id = ? AND title = ?",
                    (ngo["id"], title),
                ).fetchone()
                if opportunity is None:
                    cursor = connection.execute(
                        """
                        INSERT INTO opportunities (ngo_id, title, description)
                        VALUES (?, ?, ?)
                        """,
                        (ngo["id"], title, "Sample opportunity for the dashboard."),
                    )
                    opportunity_id = int(cursor.lastrowid)
                else:
                    opportunity_id = int(opportunity["id"])
                opportunity_ids[title] = opportunity_id

            for sample in samples:
                volunteer = _get_or_create_volunteer(
                    connection,
                    sample["volunteer_name"],
                    sample["volunteer_email"],
                )
                opportunity_id = opportunity_ids[sample["opportunity_title"]]
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO applications
                        (volunteer_id, opportunity_id, status)
                    VALUES (?, ?, ?)
                    """,
                    (
                        volunteer["id"],
                        opportunity_id,
                        sample["status"].value,
                    ),
                )
                if cursor.rowcount == 1:
                    application_id = int(cursor.lastrowid)
                    _APPLICATION_METADATA[
                        (Path(db.DB_PATH).resolve(), application_id)
                    ] = (
                        sample["created_at"],
                        sample["updated_at"],
                        sample["notes"],
                    )
                else:
                    existing = connection.execute(
                        """
                        SELECT id FROM applications
                        WHERE volunteer_id = ? AND opportunity_id = ?
                        """,
                        (volunteer["id"], opportunity_id),
                    ).fetchone()
                    if existing is None:
                        raise RuntimeError(
                            "A seeded application could not be loaded."
                        )
                    application_id = int(existing["id"])

                row = _application_row(connection, application_id)
                if row is None:
                    raise RuntimeError("A seeded application could not be loaded.")
                applications.append(_to_application(row))
    finally:
        connection.close()

    return applications
