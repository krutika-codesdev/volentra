
PRAGMA foreign_keys = ON;

-- 1. VOLUNTEERS
CREATE TABLE IF NOT EXISTS volunteers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    skills TEXT,
    interests TEXT,
    location TEXT,
    availability TEXT
);

-- 2. NGOs
CREATE TABLE IF NOT EXISTS ngos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    location TEXT,
    cause TEXT,
    mission_description TEXT
);

-- 3. OPPORTUNITIES
CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ngo_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    required_skills TEXT,
    location TEXT,
    availability TEXT,
    duration TEXT,
    volunteer_count INTEGER CHECK (volunteer_count >= 0),

    FOREIGN KEY (ngo_id) REFERENCES ngos(id)
);

-- 4. APPLICATIONS
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    volunteer_id INTEGER NOT NULL,
    opportunity_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending', 'Accepted', 'Rejected')),

    FOREIGN KEY (volunteer_id) REFERENCES volunteers(id),
    FOREIGN KEY (opportunity_id) REFERENCES opportunities(id),

    UNIQUE (volunteer_id, opportunity_id)
);

-- 5. CONTRIBUTIONS
CREATE TABLE IF NOT EXISTS contributions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL UNIQUE,
    hours_contributed REAL NOT NULL
        CHECK (hours_contributed > 0),
    activity_description TEXT NOT NULL,
    completion_status TEXT NOT NULL DEFAULT 'Pending'
        CHECK (completion_status IN ('Pending', 'Completed')),
    completed_at DATETIME,

    FOREIGN KEY (application_id) REFERENCES applications(id)
);

-- Contributions only for Accepted applications
CREATE TRIGGER IF NOT EXISTS validate_contribution_application
BEFORE INSERT ON contributions
FOR EACH ROW
WHEN NOT EXISTS (
    SELECT 1
    FROM applications
    WHERE id = NEW.application_id
      AND status = 'Accepted'
)
BEGIN
    SELECT RAISE(
        ABORT,
        'Contribution requires an Accepted application'
    );
END;
