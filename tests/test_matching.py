from ai.matching_engine import recommend_opportunities
def test_sqlite_row_records_and_ngo_cause():
    import sqlite3

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    connection.executescript("""
        CREATE TABLE volunteers (
            id INTEGER,
            skills TEXT,
            interests TEXT,
            location TEXT,
            availability TEXT
        );

        CREATE TABLE ngos (
            id INTEGER,
            name TEXT,
            cause TEXT
        );

        CREATE TABLE opportunities (
            id INTEGER,
            ngo_id INTEGER,
            title TEXT,
            description TEXT,
            required_skills TEXT,
            location TEXT,
            availability TEXT
        );

        INSERT INTO volunteers VALUES (
            1, 'Python', 'Animal Welfare',
            'Bengaluru', 'Weekends'
        );

        INSERT INTO ngos VALUES (
            1, 'Animal Care NGO', 'Animal Welfare'
        );

        INSERT INTO opportunities VALUES (
            101, 1, 'Animal Care Volunteer',
            'Help animals', 'Python',
            'Bengaluru', 'Weekends'
        );
    """)

    volunteer = connection.execute(
        "SELECT * FROM volunteers"
    ).fetchone()

    opportunity = connection.execute("""
        SELECT o.*, n.cause AS ngo_cause
        FROM opportunities o
        JOIN ngos n ON n.id = o.ngo_id
    """).fetchone()

    results = recommend_opportunities(volunteer, [opportunity])

    assert len(results) == 1
    assert results[0]["id"] == 101
    assert results[0]["text_similarity"] > 0

    connection.close()