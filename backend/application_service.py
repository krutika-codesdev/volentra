from database.db import get_connection

def get_opportunities():
    conn = get_connection()
    data = conn.execute("SELECT * FROM opportunities").fetchall()
    conn.close()
    return data

def get_volunteers():
    conn = get_connection()
    data = conn.execute("SELECT * FROM volunteers").fetchall()
    conn.close()
    return data