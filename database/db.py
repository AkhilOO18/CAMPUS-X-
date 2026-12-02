import sqlite3
from pathlib import Path
from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def migrate_db(db):
    """Safely add new columns to an existing CAMPUS-X database."""
    columns = {
        row["name"]
        for row in db.execute("PRAGMA table_info(timetable)").fetchall()
    }

    if "session_type" not in columns:
        db.execute(
            "ALTER TABLE timetable ADD COLUMN session_type TEXT NOT NULL DEFAULT 'Theory'"
        )

    if "duration_hours" not in columns:
        db.execute(
            "ALTER TABLE timetable ADD COLUMN duration_hours INTEGER NOT NULL DEFAULT 1"
        )


def init_db():
    db = get_db()

    schema_path = Path(current_app.root_path) / "database" / "schema.sql"
    db.executescript(schema_path.read_text(encoding="utf-8"))

    # Migrate existing timetable table without deleting records.
    migrate_db(db)

    # Seed demo accounts only when the database has no users.
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        demo_users = [
            ("Campus Administrator", "admin@campusx.local",
             generate_password_hash("Admin@123"), "admin", "Administration"),
            ("Faculty Demo", "faculty@campusx.local",
             generate_password_hash("Faculty@123"), "faculty", "Computer Science"),
            ("Student Demo", "student@campusx.local",
             generate_password_hash("Student@123"), "student", "Computer Science"),
        ]
        db.executemany(
            """INSERT INTO users
               (name, email, password_hash, role, department)
               VALUES (?, ?, ?, ?, ?)""",
            demo_users
        )

    # Add actual faculty accounts without removing existing accounts.
    professors = [
        ("Mr. Kanwalpreet Singh Malhi", "kanwalpreet@campusx.local"),
        ("Ms. Shama Pathania", "shama.pathania@campusx.local"),
        ("Er. Naveen Dogra", "naveen.dogra@campusx.local"),
        ("Ms. Prabha Sharma", "prabha.sharma@campusx.local"),
        ("Mr. Satish Kumar", "satish.kumar@campusx.local"),
    ]

    for name, email in professors:
        db.execute(
            """INSERT OR IGNORE INTO users
               (name, email, password_hash, role, department)
               VALUES (?, ?, ?, 'faculty', 'Computer Science')""",
            (name, email, generate_password_hash("Faculty@123"))
        )

    if db.execute("SELECT COUNT(*) FROM classrooms").fetchone()[0] == 0:
        rooms = [
            ("Room 101", "Block A", 60, "Classroom", "Available"),
            ("Room 102", "Block A", 45, "Classroom", "Available"),
            ("Room 201", "Block B", 70, "Classroom", "Available"),
            ("Computer Lab 1", "Block B", 40, "Laboratory", "Available"),
            ("Computer Lab 2", "Block B", 35, "Laboratory", "Maintenance"),
            ("Seminar Hall", "Block C", 120, "Seminar Hall", "Available"),
        ]
        db.executemany(
            """INSERT INTO classrooms
               (room_name, building, capacity, room_type, status)
               VALUES (?, ?, ?, ?, ?)""",
            rooms
        )

    # Add subjects individually so existing subject IDs and records remain intact.
    subjects = [
        ("Artificial Intelligence", "CS503", "Computer Science"),
        ("Computer Graphics", "CS552", "Computer Science"),
        ("Natural Language Processing", "CS604", "Computer Science"),
        ("Theory of Computation", "TOC", "Computer Science"),
        ("Economics", "ECON", "Computer Science"),
    ]

    for subject in subjects:
        db.execute(
            """INSERT OR IGNORE INTO subjects
               (subject_name, subject_code, department)
               VALUES (?, ?, ?)""",
            subject
        )

    if db.execute("SELECT COUNT(*) FROM batches").fetchone()[0] == 0:
        db.executemany(
            """INSERT INTO batches
               (batch_name, strength, department)
               VALUES (?, ?, ?)""",
            [
                ("CSE Semester 5", 52, "Computer Science"),
                ("CSE Semester 6", 46, "Computer Science"),
            ]
        )

    if db.execute("SELECT COUNT(*) FROM buildings").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO buildings (building_name, description) VALUES (?, ?)",
            [
                ("Block A", "Administration and general classrooms"),
                ("Block B", "Computer Science department and laboratories"),
                ("Block C", "Seminar and event facilities"),
            ]
        )

    if db.execute("SELECT COUNT(*) FROM campus_facts").fetchone()[0] == 0:
        db.executemany(
            """INSERT INTO campus_facts (subject, predicate, object)
               VALUES (?, ?, ?)""",
            [
                ("Library", "located_at", "Block A, Ground Floor"),
                ("Library", "opens_at", "9:00 AM"),
                ("Library", "closes_at", "5:00 PM"),
                ("Computer Science Department", "located_at", "Block B, Second Floor"),
                ("Computer Lab 1", "located_at", "Block B, First Floor"),
            ]
        )

    if db.execute("SELECT COUNT(*) FROM paths").fetchone()[0] == 0:
        db.executemany(
            """INSERT INTO paths (source, destination, distance, blocked)
               VALUES (?, ?, ?, ?)""",
            [
                ("Main Gate", "Block A", 120, 0),
                ("Main Gate", "Block B", 210, 0),
                ("Block A", "Block B", 95, 0),
                ("Block B", "Block C", 140, 0),
                ("Block A", "Library", 45, 0),
                ("Block B", "Computer Lab 1", 35, 0),
            ]
        )

    if db.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 0:
        db.execute(
            """INSERT INTO incidents
               (title, description, location, status)
               VALUES (?, ?, ?, ?)""",
            (
                "Welcome to CAMPUS-X",
                "This is a sample campus activity record.",
                "Main Campus",
                "Resolved"
            )
        )

    # Assign professors to their theory and practical subjects.
    faculty_subject_assignments = [
        ("kanwalpreet@campusx.local", "CS503", "Theory"),
        ("kanwalpreet@campusx.local", "CS503", "Lab"),
        ("kanwalpreet@campusx.local", "CS604", "Theory"),
        ("shama.pathania@campusx.local", "CS604", "Lab"),
        ("prabha.sharma@campusx.local", "CS552", "Theory"),
        ("prabha.sharma@campusx.local", "CS552", "Lab"),
        ("naveen.dogra@campusx.local", "TOC", "Theory"),
        ("satish.kumar@campusx.local", "ECON", "Theory"),
    ]

    for email, subject_code, session_type in faculty_subject_assignments:
        faculty_row = db.execute(
            "SELECT user_id FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        subject_row = db.execute(
            "SELECT subject_id FROM subjects WHERE subject_code = ?",
            (subject_code,)
        ).fetchone()

        if faculty_row and subject_row:
            db.execute(
                """INSERT OR IGNORE INTO faculty_subjects
                   (faculty_id, subject_id, session_type)
                   VALUES (?, ?, ?)""",
                (faculty_row["user_id"], subject_row["subject_id"], session_type)
            )

    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)

    @app.cli.command("init-db")
    def init_db_command():
        init_db()
        print("CAMPUS-X database initialized.")