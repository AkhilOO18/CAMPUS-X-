
"""CAMPUS-X Semester 5 AI Timetable Generator.

Uses:
- Constraint Satisfaction Problem (CSP)
- Backtracking Search
- Minimum Remaining Values (MRV)
- Forward checking
- Faculty-subject eligibility
- Room type and capacity constraints
- Interval-based clash detection
- Maximum 5 teaching hours per day
"""

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]

# Four theory sessions on non-lab days.
REGULAR_THEORY_SLOTS = [
    "09:00 - 10:00",
    "10:00 - 11:00",
    "11:15 - 12:15",
    "14:00 - 15:00",
]

# Theory sessions on laboratory days.
LAB_DAY_THEORY_SLOTS = [
    "09:00 - 10:00",
    "10:00 - 11:00",
    "14:00 - 15:00",
    "15:00 - 16:00",
]

LAB_SLOTS = [
    "09:00 - 12:00",
    "14:00 - 17:00",
]

# Planned Semester 5 theory distribution: 14 hours.
THEORY_PLAN = {
    "Monday": ["CS552", "TOC"],
    "Tuesday": ["CS503", "CS604", "ECON", "CS552"],
    "Wednesday": ["TOC", "ECON"],
    "Thursday": ["CS604", "CS552", "TOC", "CS503"],
    "Friday": ["CS604", "CS503"],
}

# One three-hour practical session on alternate days.
LAB_PLAN = {
    "Monday": "CS503",
    "Wednesday": "CS552",
    "Friday": "CS604",
}

MAX_DAILY_HOURS = 5


def minutes(time_text):
    hour, minute = map(int, time_text.split(":"))
    return hour * 60 + minute


def interval(slot):
    start, end = slot.split(" - ")
    return minutes(start), minutes(end)


def overlaps(slot_a, slot_b):
    start_a, end_a = interval(slot_a)
    start_b, end_b = interval(slot_b)
    return start_a < end_b and start_b < end_a


def generate_timetable(subjects, batches, faculty, rooms, faculty_subjects):
    """Generate a conflict-free weekly Semester 5 timetable."""

    if not subjects or not batches or not faculty or not rooms:
        return None, "Required subjects, batch, faculty or classrooms are missing."

    if len(batches) != 1:
        return None, "The new timetable generator expects exactly one batch: CSE Semester 5."

    batch = batches[0]
    if batch["batch_name"] != "CSE Semester 5":
        return None, "Please select the CSE Semester 5 batch."

    subject_by_code = {
        subject["subject_code"]: subject for subject in subjects
    }

    faculty_by_id = {
        member["user_id"]: member for member in faculty
    }

    eligible_faculty = {}
    for mapping in faculty_subjects:
        key = (mapping["subject_id"], mapping["session_type"])
        member = faculty_by_id.get(mapping["faculty_id"])
        if member:
            eligible_faculty.setdefault(key, []).append(member)

    available_rooms = [
        room for room in rooms
        if room["capacity"] >= batch["strength"]
    ]

    theory_rooms = [
        room for room in available_rooms
        if room["room_type"] in ("Classroom", "Seminar Hall")
    ]

    lab_rooms = [
        room for room in available_rooms
        if room["room_type"] == "Laboratory"
    ]

    tasks = []

    def add_task(day, subject_code, session_type, duration, slots):
        subject = subject_by_code.get(subject_code)
        if not subject:
            raise ValueError(
                f"Subject {subject_code} is missing from the subjects table."
            )

        faculty_options = eligible_faculty.get(
            (subject["subject_id"], session_type), []
        )

        if not faculty_options:
            raise ValueError(
                f"No faculty is mapped to {subject['subject_name']} "
                f"({session_type}). Check faculty-subject assignments."
            )

        room_options = lab_rooms if session_type == "Lab" else theory_rooms

        if not room_options:
            if session_type == "Lab":
                raise ValueError(
                    f"No available laboratory can accommodate "
                    f"{batch['strength']} students. Register an available "
                    f"laboratory with sufficient capacity."
                )
            raise ValueError(
                f"No available classroom can accommodate "
                f"{batch['strength']} students."
            )

        tasks.append({
            "day": day,
            "subject": subject,
            "session_type": session_type,
            "duration": duration,
            "batch": batch,
            "faculty_options": faculty_options,
            "room_options": room_options,
            "slots": slots,
        })

    try:
        for day, subject_codes in THEORY_PLAN.items():
            slots = (
                LAB_DAY_THEORY_SLOTS
                if day in LAB_PLAN
                else REGULAR_THEORY_SLOTS
            )

            for subject_code in subject_codes:
                add_task(day, subject_code, "Theory", 1, slots)

        for day, subject_code in LAB_PLAN.items():
            add_task(day, subject_code, "Lab", 3, LAB_SLOTS)

    except ValueError as error:
        return None, str(error)

    # Generate candidate faculty, room and time combinations.
    domains = []
    for task in tasks:
        candidates = []

        for member in task["faculty_options"]:
            for room in task["room_options"]:
                for slot in task["slots"]:
                    candidates.append({
                        "faculty": member,
                        "room": room,
                        "day": task["day"],
                        "time_slot": slot,
                    })

        domains.append(candidates)

    assigned = {}
    faculty_load = {member["user_id"]: 0 for member in faculty}
    assignments_tested = 0
    backtracks = 0

    def valid(index, candidate):
        task = tasks[index]
        candidate_day = candidate["day"]
        candidate_slot = candidate["time_slot"]

        # Check all previously assigned sessions.
        for other_index, other in assigned.items():
            other_task = tasks[other_index]

            if other["day"] != candidate_day:
                continue

            if not overlaps(candidate_slot, other["time_slot"]):
                continue

            # One batch cannot attend two sessions simultaneously.
            if task["batch"]["batch_id"] == other_task["batch"]["batch_id"]:
                return False

            # One faculty member cannot teach two sessions simultaneously.
            if candidate["faculty"]["user_id"] == other["faculty"]["user_id"]:
                return False

            # One room cannot host two sessions simultaneously.
            if candidate["room"]["room_id"] == other["room"]["room_id"]:
                return False

        # Enforce the daily five-hour limit.
        daily_hours = task["duration"]
        for other_index, other in assigned.items():
            if other["day"] == candidate_day:
                daily_hours += tasks[other_index]["duration"]

        if daily_hours > MAX_DAILY_HOURS:
            return False

        return True

    def search():
        nonlocal assignments_tested, backtracks

        if len(assigned) == len(tasks):
            return True

        # MRV: select the unassigned task with the fewest legal candidates.
        remaining = []

        for index in range(len(tasks)):
            if index not in assigned:
                legal = [
                    candidate for candidate in domains[index]
                    if valid(index, candidate)
                ]
                remaining.append((len(legal), index, legal))

        remaining.sort(key=lambda item: item[0])
        _, index, legal_values = remaining[0]

        if not legal_values:
            return False

        task = tasks[index]

        # Prefer earlier periods and less-loaded faculty.
        legal_values.sort(
            key=lambda candidate: (
                faculty_load[candidate["faculty"]["user_id"]],
                candidate["time_slot"],
                candidate["room"]["capacity"],
            )
        )

        for candidate in legal_values:
            assignments_tested += 1
            assigned[index] = candidate

            faculty_id = candidate["faculty"]["user_id"]
            faculty_load[faculty_id] += task["duration"]

            # Forward checking: every remaining task must retain a legal option.
            possible = True
            for other_index in range(len(tasks)):
                if other_index not in assigned:
                    if not any(
                        valid(other_index, option)
                        for option in domains[other_index]
                    ):
                        possible = False
                        break

            if possible and search():
                return True

            del assigned[index]
            faculty_load[faculty_id] -= task["duration"]
            backtracks += 1

        return False

    if not search():
        return None, (
            "No conflict-free timetable could be generated. "
            "Check faculty availability, room capacity and room resources."
        )

    result = []

    for index, candidate in assigned.items():
        task = tasks[index]
        subject = task["subject"]
        room = candidate["room"]
        member = candidate["faculty"]

        result.append({
            "subject_id": subject["subject_id"],
            "subject_name": subject["subject_name"],
            "subject_code": subject["subject_code"],
            "batch_id": batch["batch_id"],
            "batch_name": batch["batch_name"],
            "faculty_id": member["user_id"],
            "faculty_name": member["name"],
            "room_id": room["room_id"],
            "room_name": room["room_name"],
            "building": room["building"],
            "day": candidate["day"],
            "time_slot": candidate["time_slot"],
            "session_type": task["session_type"],
            "duration_hours": task["duration"],
        })

    result.sort(
        key=lambda item: (
            DAYS.index(item["day"]),
            interval(item["time_slot"])[0],
        )
    )

    daily_distribution = {day: 0 for day in DAYS}
    daily_hours = {day: 0 for day in DAYS}

    for item in result:
        daily_distribution[item["day"]] += 1
        daily_hours[item["day"]] += item["duration_hours"]

    stats = {
        "tasks": len(tasks),
        "assignments_tested": assignments_tested,
        "backtracks": backtracks,
        "faculty_workload": faculty_load,
        "daily_distribution": daily_distribution,
        "daily_hours": daily_hours,
    }

    return result, stats
