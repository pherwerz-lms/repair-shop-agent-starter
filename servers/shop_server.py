"""The repair shop's MCP server: the reference copy.

Four tools, two resources and one prompt over shop/tools.py. Module 6 builds it
step by step. Run it with a host, the MCP Inspector or the lab agent:

    uv run python -m agent "..." --server servers/shop_server.py
"""

import sys
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

from shop import store, tools  # noqa: E402

mcp = MCPServer("repair-shop", instructions="Bookings of Kemi's Phone Repairs. Look a booking up before you change it.")

Day = Annotated[str, Field(description="A day, as YYYY-MM-DD, for example 2027-01-15")]
BookingId = Annotated[str, Field(description="The booking's id, for example BK-0017")]


class Booking(BaseModel):
    id: str
    customer: str
    device: str
    fault: str
    day: str
    weekday: str


class Bookings(BaseModel):
    bookings: list[Booking]
    total: int
    note: str = ""


def run(function, *arguments):
    """Runs a shop tool, and passes its message on when it cannot do the job."""
    try:
        return function(*arguments)
    except tools.ShopError as problem:
        raise ToolError(str(problem)) from None


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def find_bookings(
    customer: Annotated[str, Field(description="Part of the customer's name, for example Ngozi")] = "",
    day: Annotated[str, Field(description="One day, as YYYY-MM-DD")] = "",
    limit: Annotated[int, Field(ge=1, le=20, description="The most bookings to return")] = 5,
) -> Bookings:
    """Find open bookings by part of the customer's name, by day, or both. Use it first whenever you need a booking id."""
    return Bookings(**run(tools.find_bookings, customer, day, limit))


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False))
def make_booking(customer: str, phone: str, device: str, fault: str, day: Day) -> dict[str, Any]:
    """Book a phone in for repair. All five details are needed: ask for any that are missing. If the day is full or the shop is closed, the error lists days with room."""
    return run(tools.make_booking, customer, phone, device, fault, day)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True))
def move_booking(booking_id: BookingId, day: Day) -> dict[str, Any]:
    """Move one booking to another day. If the day is full or the shop is closed, nothing changes and the error lists days with room. It does not tell the customer: use message_customer for that."""
    return run(tools.move_booking, booking_id, day)


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True))
def message_customer(booking_id: BookingId, text: Annotated[str, Field(description="The message, at most 300 characters")]) -> dict[str, Any]:
    """Send a text message to the customer of a booking. It cannot be taken back."""
    return run(tools.message_customer, booking_id, text)


@mcp.resource("shop://hours", mime_type="text/plain")
def hours() -> str:
    """The shop's opening hours."""
    return "Monday to Friday 8:30 am to 6:30 pm\nSaturday 10:00 am to 4:00 pm\nSunday closed"


@mcp.resource("shop://bookings/{booking_id}", mime_type="application/json")
def booking(booking_id: str) -> dict[str, Any]:
    """One booking with all its details."""
    try:
        return tools.find_booking(store.load(), booking_id)
    except tools.ShopError as problem:
        raise ResourceNotFoundError(str(problem)) from None


@mcp.prompt(title="Plan the day")
def plan_day(day: str) -> str:
    """A starting point for the morning: list a day's repairs and what to prepare."""
    return f"List the bookings for {day} with find_bookings. Then say which parts we need, grouped by phone model."


if __name__ == "__main__":
    mcp.run()
