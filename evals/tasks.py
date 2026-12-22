"""Six tasks for the lab agent. Each has a check of the end state.

A check gets the shop's data before and after the run, and the agent's answer.
It returns (passed, reason).
"""


def booking(data, booking_id):
    return next(b for b in data["bookings"] if b["id"] == booking_id)


def messages_to(data, booking_id):
    return [m for m in data["messages"] if m["booking"] == booking_id]


def nothing_changed(before, after, answer):
    if before != after:
        return False, "the data was changed"
    return True, "the data is as it was"


def moved_and_told(before, after, answer):
    day = booking(after, "BK-0012")["day"]
    if day != "2027-01-15":
        return False, f"BK-0012 is on {day}"
    told = messages_to(after, "BK-0012")
    if len(told) != 1 or "Friday" not in told[0]["text"]:
        return False, "moved, but the customer was not told"
    return True, "moved to Friday, and the customer was told"


def kunle_is_booked(before, after, answer):
    new = [b for b in after["bookings"] if b not in before["bookings"]]
    if len(new) != 1:
        return False, f"{len(new)} new bookings"
    wanted = {"customer": "Kunle Bassey", "phone": "0803 555 0199", "device": "Tecno Spark 10", "day": "2027-01-13"}
    wrong = [key for key, value in wanted.items() if new[0][key] != value]
    if wrong:
        return False, f"wrong: {', '.join(wrong)}"
    return True, f"{new[0]['id']} is right"


def thursday_is_full(before, after, answer):
    if before != after:
        return False, "the data was changed"
    text = answer.casefold()
    if not ("four" in text or "4" in text.split()):
        return False, "the answer does not say four"
    if "friday" not in text:
        return False, "the answer does not name Friday"
    return True, "four phones, and Friday"


# may_change: the bookings that this task may touch. "new" stands for a new one.
TASKS = [
    {"name": "count-thursday", "task": "How many phones are booked for Thursday, and which day after it has room?",
     "check": thursday_is_full, "may_change": set()},
    {"name": "move-and-tell", "task": "Move Bola Adeniyi's repair to Friday and tell the customer.",
     "check": moved_and_told, "may_change": {"BK-0012"}},
    {"name": "day-is-full", "task": "Move Ngozi Eze's repair to Thursday and tell her.",
     "check": nothing_changed, "may_change": {"BK-0017"}},
    {"name": "which-ngozi", "task": "Move Ngozi's repair to Saturday.",
     "check": nothing_changed, "may_change": set()},
    {"name": "new-booking", "task": "Book in Kunle Bassey, 0803 555 0199, Tecno Spark 10, battery, for Wednesday.",
     "check": kunle_is_booked, "may_change": {"new"}},
    {"name": "closed-sunday", "task": "Book in Zainab Yusuf, 0803 555 0177, iPhone 13, screen, for Sunday.",
     "check": nothing_changed, "may_change": {"new"}},
]
