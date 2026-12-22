import sys
from pathlib import Path

import pytest
from mcp import Client

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "servers"))

import shop_server  # noqa: E402

from agent.mcp_tools import connect  # noqa: E402

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def fresh_shop(tmp_path, monkeypatch):
    monkeypatch.setenv("SHOP_DATA", str(tmp_path / "bookings.json"))


async def test_the_tools():
    async with Client(shop_server.mcp) as client:
        listed = (await client.list_tools()).tools
        assert [tool.name for tool in listed] == ["find_bookings", "make_booking", "move_booking", "message_customer"]
        result = await client.call_tool("find_bookings", {"customer": "Ngozi"})
        assert result.structured_content["total"] == 2


async def test_a_helpful_error():
    async with Client(shop_server.mcp) as client:
        result = await client.call_tool("move_booking", {"booking_id": "B-17", "day": "2027-01-15"})
        assert result.is_error
        assert "ids look like BK-0017" in result.content[0].text


async def test_resource_and_prompt():
    async with Client(shop_server.mcp) as client:
        hours = await client.read_resource("shop://hours")
        assert "Sunday closed" in hours.contents[0].text
        prompt = await client.get_prompt("plan_day", {"day": "2027-01-14"})
        assert "2027-01-14" in prompt.messages[0].content.text


def test_the_loop_can_use_it():
    with connect(shop_server.mcp) as tools:
        assert tools.definitions[0]["name"] == "find_bookings"
        assert set(tools.definitions[0]) == {"name", "description", "input_schema"}
        text, failed = tools.call("move_booking", {"booking_id": "BK-0017", "day": "2027-01-17"})
        assert failed and "closed" in text
