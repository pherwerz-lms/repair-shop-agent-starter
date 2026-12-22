"""The shop's four tools. Each does one whole job for the person at the desk.

A tool returns a dictionary with the fields that an agent needs. When it cannot
do the job, it raises ShopError with a message that says what to do next.
"""

import re
from datetime import date, timedelta

from shop import store


class ShopError(Exception):
    """A message for the agent: what is wrong, and what to do about it."""


def day_name(day):
    return date.fromisoformat(day).strftime("%A")


def read_day(text):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise ShopError(f"'{text}' is not a day I can read. Write it as YYYY-MM-DD, for example 2027-01-15.") from None


def on_day(data, day):
    return [b for b in data["bookings"] if b["day"] == day and b["status"] == "booked"]


def days_with_room(data, after, count=3):
    found = []
    day = date.fromisoformat(after)
    while len(found) < count:
        day += timedelta(days=1)
        if day.weekday() != 6 and len(on_day(data, day.isoformat())) < data["per_day"]:
            found.append(day.isoformat())
    return found


def check_day(data, day):
    """Raises ShopError if the shop cannot take one more phone on this day."""
    if day < data["today"]:
        raise ShopError(f"{day} is in the past. Today is {data['today']}.")
    room = ", ".join(days_with_room(data, day))
    if day_name(day) == "Sunday":
        raise ShopError(f"{day} is a Sunday, and the shop is closed. Days with room: {room}.")
    if len(on_day(data, day)) >= data["per_day"]:
        raise ShopError(f"{day_name(day)} {day} is full. Days with room: {room}.")


def find_booking(data, booking_id):
    if not re.fullmatch(r"BK-\d{4}", booking_id):
        raise ShopError(f"No booking with id {booking_id}; ids look like BK-0017. Use find_bookings to look one up by name.")
    for booking in data["bookings"]:
        if booking["id"] == booking_id:
            return booking
    raise ShopError(f"No booking with id {booking_id}. Use find_bookings to look one up by name.")


def find_bookings(customer="", day="", limit=5):
    """Find open bookings by customer name, by day, or both."""
    data = store.load()
    if day:
        day = read_day(day)
    found = [
        b for b in data["bookings"]
        if b["status"] == "booked"
        and customer.casefold() in b["customer"].casefold()
        and (not day or b["day"] == day)
    ]
    rows = [
        {"id": b["id"], "customer": b["customer"], "device": b["device"], "fault": b["fault"],
         "day": b["day"], "weekday": day_name(b["day"])}
        for b in found[:limit]
    ]
    result = {"bookings": rows, "total": len(found)}
    if len(found) > limit:
        result["note"] = f"{len(found) - limit} more. Search by customer or day to see fewer."
    return result


def make_booking(customer, phone, device, fault, day):
    """Book a phone in for repair on a day."""
    data = store.load()
    for name, value in (("customer", customer), ("phone", phone), ("device", device), ("fault", fault)):
        if not value.strip():
            raise ShopError(f"{name} is empty. Ask the customer for it, then call make_booking again.")
    day = read_day(day)
    check_day(data, day)
    booking_id = f"BK-{data['next_id']:04d}"
    data["next_id"] += 1
    data["bookings"].append({
        "id": booking_id, "customer": customer, "phone": phone, "device": device,
        "fault": fault, "day": day, "status": "booked",
    })
    store.save(data)
    return {"id": booking_id, "day": day, "weekday": day_name(day)}


def move_booking(booking_id, day):
    """Move a booking to another day."""
    data = store.load()
    booking = find_booking(data, booking_id)
    if booking["status"] != "booked":
        raise ShopError(f"{booking_id} is already {booking['status']}, so it cannot be moved.")
    day = read_day(day)
    if booking["day"] == day:
        raise ShopError(f"{booking_id} is already on {day_name(day)} {day}. Nothing was changed.")
    check_day(data, day)
    old = booking["day"]
    booking["day"] = day
    store.save(data)
    return {"id": booking_id, "moved_from": old, "moved_to": day, "weekday": day_name(day)}


def message_customer(booking_id, text):
    """Send a text message to the customer of a booking."""
    data = store.load()
    booking = find_booking(data, booking_id)
    if not text.strip():
        raise ShopError("The message is empty. Write what the customer should know.")
    if len(text) > 300:
        raise ShopError(f"The message has {len(text)} characters. Keep it to 300 or fewer.")
    data["messages"].append({"booking": booking_id, "to": booking["phone"], "text": text})
    store.save(data)
    return {"sent_to": booking["customer"], "booking": booking_id}


FUNCTIONS = {
    "find_bookings": find_bookings,
    "make_booking": make_booking,
    "move_booking": move_booking,
    "message_customer": message_customer,
}


def text_field(description):
    return {"type": "string", "description": description}


DEFINITIONS = [
    {
        "name": "find_bookings",
        "description": "Find open bookings by part of the customer's name, by day, or both. With neither, it lists the next ones. Use it first whenever you need a booking id.",
        "input_schema": {
            "type": "object",
            "properties": {
                "customer": text_field("Part of the customer's name, for example Ngozi"),
                "day": text_field("One day, as YYYY-MM-DD"),
                "limit": {"type": "integer", "description": "The most bookings to return. 5 if left out."},
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "make_booking",
        "description": "Book a phone in for repair. All five details are needed: ask for any that are missing. If the day is full or the shop is closed, the error lists days with room.",
        "input_schema": {
            "type": "object",
            "properties": {
                "customer": text_field("The customer's full name"),
                "phone": text_field("The number to reach the customer on"),
                "device": text_field("The phone model, for example Tecno Spark 10"),
                "fault": text_field("What is wrong, for example screen or battery"),
                "day": text_field("The day, as YYYY-MM-DD"),
            },
            "required": ["customer", "phone", "device", "fault", "day"],
            "additionalProperties": False,
        },
    },
    {
        "name": "move_booking",
        "description": "Move one booking to another day. If the day is full or the shop is closed, nothing changes and the error lists days with room. It does not tell the customer: use message_customer for that.",
        "input_schema": {
            "type": "object",
            "properties": {
                "booking_id": text_field("The booking's id, for example BK-0017"),
                "day": text_field("The new day, as YYYY-MM-DD"),
            },
            "required": ["booking_id", "day"],
            "additionalProperties": False,
        },
    },
    {
        "name": "message_customer",
        "description": "Send a text message to the customer of a booking. It cannot be taken back. Use it after a change that the customer should know about.",
        "input_schema": {
            "type": "object",
            "properties": {
                "booking_id": text_field("The booking's id, for example BK-0017"),
                "text": text_field("The message, at most 300 characters"),
            },
            "required": ["booking_id", "text"],
            "additionalProperties": False,
        },
    },
]
