
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "app.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()

    try:
        with conn:
            with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
                schema = schema_file.read()

            conn.executescript(schema)
    finally:
        conn.close()

    print("Database initialized successfully.")


if __name__ == "__main__":
    init_db()
