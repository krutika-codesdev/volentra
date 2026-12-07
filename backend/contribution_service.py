"""SQLite-backed volunteer contribution workflow."""

import math
import sqlite3
from datetime import datetime, timezone

from database import db


class ContributionNotFoundError(LookupError):
    """Raised when a contribution does not exist."""


class ContributionAlreadyExistsError(ValueError):
    """Raised when an application already has a contribution."""


def _ensure_database():
    db.init_db()


def submit_contribution(
    application_id: int,
    volunteer_id: int,
    hours_contributed: float,
    activity_description: str,
) -> int:
    """Submit one contribution for an accepted volunteer application."""

    if not isinstance(hours_contributed, (int, float)) or isinstance(
        hours_contributed, bool
    ):
        raise ValueError("Hours must be a valid number.")

    hours = float(hours_contributed)

    if not math.isfinite(hours) or hours <= 0:
        raise ValueError("Hours contributed must be greater than zero.")

    if not isinstance(activity_description, str) or not activity_description.strip():
        raise ValueError("Activity description is required.")

    _ensure_database()
    conn = db.get_connection()

    try:
        with conn:
            application = conn.execute(
                """
                SELECT id
                FROM applications
                WHERE id = ?
                  AND volunteer_id = ?
                  AND status = 'Accepted'
                """,
                (application_id, volunteer_id),
            ).fetchone()

            if application is None:
                raise ValueError(
                    "Only accepted applications belonging to you "
                    "can receive contributions."
                )

            existing = conn.execute(
                "SELECT id FROM contributions WHERE application_id = ?",
                (application_id,),
            ).fetchone()

            if existing:
                raise ContributionAlreadyExistsError(
                    "A contribution has already been submitted for this application."
                )

            cursor = conn.execute(
                """
                INSERT INTO contributions (
                    application_id,
                    hours_contributed,
                    activity_description,
                    completion_status
                )
                VALUES (?, ?, ?, 'Pending')
                """,
                (application_id, hours, activity_description.strip()),
            )

            return int(cursor.lastrowid)

    except sqlite3.IntegrityError as error:
        if "UNIQUE constraint failed" in str(error):
            raise ContributionAlreadyExistsError(
                "A contribution has already been submitted for this application."
            ) from error
        raise
    finally:
        conn.close()


def list_volunteer_contributions(volunteer_id: int) -> list[dict]:
    """List contributions belonging to one volunteer."""

    _ensure_database()
    conn = db.get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                c.id AS contribution_id,
                c.application_id,
                c.hours_contributed,
                c.activity_description,
                c.completion_status,
                c.completed_at,
                o.title AS opportunity_title,
                n.name AS ngo_name
            FROM contributions c
            JOIN applications a ON a.id = c.application_id
            JOIN opportunities o ON o.id = a.opportunity_id
            JOIN ngos n ON n.id = o.ngo_id
            WHERE a.volunteer_id = ?
            ORDER BY c.id DESC
            """,
            (volunteer_id,),
        ).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


def list_ngo_contributions(ngo_id: int) -> list[dict]:
    """List contributions for opportunities owned by one NGO."""

    _ensure_database()
    conn = db.get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                c.id AS contribution_id,
                c.application_id,
                c.hours_contributed,
                c.activity_description,
                c.completion_status,
                c.completed_at,
                v.name AS volunteer_name,
                v.email AS volunteer_email,
                o.title AS opportunity_title
            FROM contributions c
            JOIN applications a ON a.id = c.application_id
            JOIN volunteers v ON v.id = a.volunteer_id
            JOIN opportunities o ON o.id = a.opportunity_id
            WHERE o.ngo_id = ?
            ORDER BY c.id DESC
            """,
            (ngo_id,),
        ).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


def mark_contribution_completed(
    contribution_id: int,
    ngo_id: int,
) -> None:
    """Allow the owning NGO to verify and complete a contribution."""

    _ensure_database()
    conn = db.get_connection()

    try:
        with conn:
            contribution = conn.execute(
                """
                SELECT c.id, c.completion_status
                FROM contributions c
                JOIN applications a ON a.id = c.application_id
                JOIN opportunities o ON o.id = a.opportunity_id
                WHERE c.id = ? AND o.ngo_id = ?
                """,
                (contribution_id, ngo_id),
            ).fetchone()

            if contribution is None:
                raise ContributionNotFoundError(
                    "Contribution not found for this NGO."
                )

            if contribution["completion_status"] == "Completed":
                return

            conn.execute(
                """
                UPDATE contributions
                SET completion_status = 'Completed',
                    completed_at = ?
                WHERE id = ?
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    contribution_id,
                ),
            )
    finally:
        conn.close()