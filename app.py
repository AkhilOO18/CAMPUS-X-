from flask import Flask, render_template, redirect, url_for, flash, request, session
from werkzeug.security import check_password_hash
from functools import wraps
from config import Config
from database.db import get_db, init_db, init_app
from ai.timetable_solver import generate_timetable

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    init_app(app)

    with app.app_context():
        init_db()

    def login_required(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if "user_id" not in session:
                flash("Please log in to access CAMPUS-X.", "warning")
                return redirect(url_for("login"))
            return view(**kwargs)
        return wrapped_view

    def role_required(*roles):
        def decorator(view):
            @wraps(view)
            def wrapped_view(**kwargs):
                if "user_id" not in session:
                    flash("Please log in first.", "warning")
                    return redirect(url_for("login"))
                if session.get("role") not in roles:
                    flash("You do not have permission to access that page.", "danger")
                    return redirect(url_for("dashboard"))
                return view(**kwargs)
            return wrapped_view
        return decorator

    @app.context_processor
    def inject_user():
        return {"current_user": session.get("name"), "current_role": session.get("role")}

    @app.route("/")
    def index():
        if "user_id" in session:
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = get_db().execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session["user_id"] = user["user_id"]
                session["name"] = user["name"]
                session["email"] = user["email"]
                session["role"] = user["role"]
                session["department"] = user["department"]
                flash(f"Welcome back, {user['name']}!", "success")
                return redirect(url_for("dashboard"))

            flash("Invalid email or password. Please try again.", "danger")

        return render_template("login.html")

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        db = get_db()
        stats = {
            "classrooms": db.execute("SELECT COUNT(*) FROM classrooms").fetchone()[0],
            "available": db.execute("SELECT COUNT(*) FROM classrooms WHERE status='Available'").fetchone()[0],
            "faculty": db.execute("SELECT COUNT(*) FROM users WHERE role='faculty'").fetchone()[0],
            "students": db.execute("SELECT COUNT(*) FROM users WHERE role='student'").fetchone()[0],
            "incidents": db.execute("SELECT COUNT(*) FROM incidents WHERE status='Open'").fetchone()[0],
        }
        rooms = db.execute(
            "SELECT room_name, building, capacity, room_type, status FROM classrooms ORDER BY room_id LIMIT 5"
        ).fetchall()
        incidents = db.execute(
            "SELECT title, location, status, created_at FROM incidents ORDER BY incident_id DESC LIMIT 5"
        ).fetchall()
        return render_template("dashboard.html", stats=stats, rooms=rooms, incidents=incidents)

    @app.route("/classrooms", methods=["GET", "POST"])
    @role_required("admin")
    def classrooms():
        db = get_db()
        if request.method == "POST":
            room_name = request.form.get("room_name", "").strip()
            building = request.form.get("building", "").strip()
            room_type = request.form.get("room_type", "")
            status = request.form.get("status", "Available")
            try:
                capacity = int(request.form.get("capacity", "0"))
                if not room_name or not building or capacity <= 0:
                    raise ValueError
                if room_type not in ("Classroom", "Laboratory", "Seminar Hall"):
                    raise ValueError
                if status not in ("Available", "Maintenance"):
                    raise ValueError
                db.execute(
                    """INSERT INTO classrooms (room_name, building, capacity, room_type, status)
                       VALUES (?, ?, ?, ?, ?)""",
                    (room_name, building, capacity, room_type, status)
                )
                db.commit()
                flash("Classroom added successfully.", "success")
                return redirect(url_for("classrooms"))
            except ValueError:
                flash("Enter valid classroom details. Capacity must be a positive number.", "danger")
            except Exception:
                db.rollback()
                flash("Could not add classroom. Check that the room name is unique.", "danger")

        rooms = db.execute("SELECT * FROM classrooms ORDER BY room_id DESC").fetchall()
        return render_template("classrooms.html", rooms=rooms)

    @app.route("/classrooms/<int:room_id>/delete", methods=["POST"])
    @role_required("admin")
    def delete_classroom(room_id):
        db = get_db()
        try:
            db.execute("DELETE FROM classrooms WHERE room_id = ?", (room_id,))
            db.commit()
            flash("Classroom deleted.", "success")
        except Exception:
            db.rollback()
            flash("This classroom cannot be deleted because another record may refer to it.", "danger")
        return redirect(url_for("classrooms"))

   
    @app.route("/timetable", methods=["GET", "POST"])
    @login_required
    def timetable():
        db = get_db()
        stats = None

        if request.method == "POST":
            if session.get("role") != "admin":
                flash("Only an administrator can generate the timetable.", "danger")
                return redirect(url_for("timetable"))

            # Only schedule CSE Semester 5.
            batch_row = db.execute(
                "SELECT * FROM batches WHERE batch_name = ?",
                ("CSE Semester 5",)
            ).fetchone()

            if not batch_row:
                flash("CSE Semester 5 batch was not found.", "danger")
                return redirect(url_for("timetable"))

            subjects = [
                dict(row) for row in db.execute(
                    "SELECT * FROM subjects ORDER BY subject_id"
                ).fetchall()
            ]

            batches = [dict(batch_row)]

            faculty = [
                dict(row) for row in db.execute(
                    """SELECT user_id, name, department
                       FROM users
                       WHERE role = 'faculty'
                       ORDER BY user_id"""
                ).fetchall()
            ]

            rooms = [
                dict(row) for row in db.execute(
                    """SELECT room_id, room_name, building,
                              capacity, room_type
                       FROM classrooms
                       WHERE status = 'Available'
                       ORDER BY capacity"""
                ).fetchall()
            ]

            faculty_subjects = [
                dict(row) for row in db.execute(
                    """SELECT faculty_id, subject_id, session_type
                       FROM faculty_subjects"""
                ).fetchall()
            ]

            assignments, result = generate_timetable(
                subjects,
                batches,
                faculty,
                rooms,
                faculty_subjects
            )

            if assignments is None:
                flash(result, "danger")
            else:
                try:
                    # Replace only Semester 5 timetable records.
                    db.execute(
                        "DELETE FROM timetable WHERE batch_id = ?",
                        (batch_row["batch_id"],)
                    )

                    db.executemany(
                        """INSERT INTO timetable
                           (subject_id, room_id, faculty_id, batch_id,
                            day, time_slot, session_type, duration_hours)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        [
                            (
                                item["subject_id"],
                                item["room_id"],
                                item["faculty_id"],
                                item["batch_id"],
                                item["day"],
                                item["time_slot"],
                                item["session_type"],
                                item["duration_hours"],
                            )
                            for item in assignments
                        ]
                    )

                    db.commit()
                    stats = result

                    flash(
                        f"AI timetable generated successfully: "
                        f"{len(assignments)} sessions scheduled.",
                        "success"
                    )

                except Exception as error:
                    db.rollback()
                    print("Timetable save error:", error)
                    flash(
                        "The timetable could not be saved. "
                        "Check the application terminal for details.",
                        "danger"
                    )

        entries = db.execute(
            """SELECT t.day, t.time_slot,
                      t.session_type, t.duration_hours,
                      s.subject_name, s.subject_code,
                      b.batch_name,
                      u.name AS faculty_name,
                      c.room_name, c.building
               FROM timetable t
               JOIN subjects s ON s.subject_id = t.subject_id
               JOIN batches b ON b.batch_id = t.batch_id
               JOIN users u ON u.user_id = t.faculty_id
               JOIN classrooms c ON c.room_id = t.room_id
               WHERE b.batch_name = 'CSE Semester 5'
               ORDER BY
                   CASE t.day
                       WHEN 'Monday' THEN 1
                       WHEN 'Tuesday' THEN 2
                       WHEN 'Wednesday' THEN 3
                       WHEN 'Thursday' THEN 4
                       WHEN 'Friday' THEN 5
                       ELSE 6
                   END,
                   t.time_slot"""
        ).fetchall()

        return render_template(
            "timetable.html",
            entries=entries,
            stats=stats
        )
    @app.route("/profile")
    @login_required
    def profile():
        user = get_db().execute(
            "SELECT name, email, role, department, created_at FROM users WHERE user_id = ?",
            (session["user_id"],)
        ).fetchone()
        return render_template("profile.html", user=user)

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    return app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
