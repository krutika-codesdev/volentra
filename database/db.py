
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "app.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
_DB_INITIALIZED = False
_DB_INITIALIZED_PATHS: set[Path] = set()


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    global _DB_INITIALIZED

    database_path = Path(DB_PATH).resolve()
    if (
        _DB_INITIALIZED
        and database_path in _DB_INITIALIZED_PATHS
        and database_path.exists()
    ):
        return

    conn = get_connection()

    try:
        with conn:
            with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
                schema = schema_file.read()

            conn.executescript(schema)
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS application_metadata (
                    application_id INTEGER PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    notes TEXT,
                    FOREIGN KEY (application_id)
                        REFERENCES applications(id)
                        ON DELETE CASCADE
                );

                CREATE TRIGGER IF NOT EXISTS prevent_reopen_with_contribution
                BEFORE UPDATE OF status ON applications
                FOR EACH ROW
                WHEN OLD.status = 'Accepted'
                  AND NEW.status = 'Pending'
                  AND EXISTS (
                      SELECT 1
                      FROM contributions
                      WHERE application_id = OLD.id
                  )
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Cannot reopen an application with a contribution record'
                    );
                END;
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO application_metadata
                    (application_id, created_at, updated_at)
                SELECT
                    id,
                    strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now'),
                    strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')
                FROM applications
                """
            )
    finally:
        conn.close()

    _DB_INITIALIZED = True
    _DB_INITIALIZED_PATHS.add(database_path)
    print("Database initialized successfully.")


if __name__ == "__main__":
    init_db()
