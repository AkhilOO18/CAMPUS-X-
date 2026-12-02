# CAMPUS-X — Phase 1

A local Smart University Management System prototype built with Python, Flask, SQLite, HTML, CSS and JavaScript.

## Requirements
- Python 3.12+ (Python 3.14 is the intended setup)
- VS Code
- Windows PowerShell

## 1. Open the project
Extract the ZIP. In VS Code choose **File → Open Folder** and select `CAMPUS-X`.

## 2. Create a virtual environment
Open **Terminal → New Terminal** and run:

```powershell
py -3.14 -m venv .venv
```

If `py -3.14` is not recognized, try:

```powershell
python -m venv .venv
```

## 3. Activate it

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use this for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 4. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Run the application

```powershell
python run.py
```

Open this address in your browser:

http://127.0.0.1:5000

The SQLite database is created automatically at `instance/campus.db` on first run.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@campusx.local | Admin@123 |
| Faculty | faculty@campusx.local | Faculty@123 |
| Student | student@campusx.local | Student@123 |

These are development-only demo credentials. Change them before any real deployment.

## Phase 1 features
- Role-based login for Admin, Faculty and Student
- Separate role-aware dashboards
- SQLite database and sample campus data
- Admin classroom management (add and delete)
- Profile page
- Responsive dashboard layout

## Stop the server
In the terminal where Flask is running, press `Ctrl + C`.

## Troubleshooting
- If `py` is not recognized, use `python` instead.
- If Flask is not found, confirm the virtual environment is active and run `pip install -r requirements.txt`.
- If port 5000 is busy, stop the other app or change the port in `run.py`.
- If you change the database schema during development, stop the app and remove `instance/campus.db` to recreate the demo database. This deletes local demo data.
- The Google Fonts import is optional; the interface falls back to system fonts if internet access is unavailable.


## Phase 2 — AI Timetable Generator

The AI Timetable page (`/timetable`) generates a weekly schedule using a constraint-satisfaction approach. It schedules each subject for each batch in the same department, selects available rooms with sufficient capacity, and prevents faculty, batch, and room clashes. The search uses recursive backtracking and the Minimum Remaining Values (MRV) heuristic. Only a successfully generated schedule replaces the saved timetable.

To use it, sign in with the admin demo account and open **AI Timetable** in the sidebar. Ensure subjects, batches, faculty, and available rooms exist in the database. The included demo data provides three subjects, two batches, one faculty member, and available rooms.

The scheduling horizon is Monday to Friday with six one-hour slots per day. The current prototype assigns a faculty member from the subject department; if none exists, it falls back to the available faculty list. For a production version, add explicit subject-faculty assignments, faculty availability, practical/lab requirements, lunch breaks, and user-configurable time slots.
