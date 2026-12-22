import pytest

from shop import store, tools


@pytest.fixture(autouse=True)
def fresh_shop(tmp_path, monkeypatch):
    monkeypatch.setenv("SHOP_DATA", str(tmp_path / "bookings.json"))


def test_find_by_name_and_day():
    assert tools.find_bookings(customer="ngozi")["total"] == 2
    assert tools.find_bookings(customer="ngozi", day="2027-01-15")["bookings"][0]["id"] == "BK-0019"


def test_a_long_list_is_cut_with_a_note():
    result = tools.find_bookings(limit=5)
    assert len(result["bookings"]) == 5
    assert result["note"].startswith("9 more")


def test_move():
    assert tools.move_booking("BK-0017", "2027-01-15")["weekday"] == "Friday"
    assert tools.find_booking(store.load(), "BK-0017")["day"] == "2027-01-15"


@pytest.mark.parametrize("booking_id, day, words", [
    ("B-17", "2027-01-15", "ids look like BK-0017"),
    ("BK-0017", "2027-01-14", "is full. Days with room: 2027-01-15"),
    ("BK-0017", "2027-01-17", "the shop is closed"),
    ("BK-0017", "2027-01-08", "in the past"),
    ("BK-0017", "Friday", "YYYY-MM-DD"),
    ("BK-0009", "2027-01-15", "already collected"),
])
def test_errors_say_what_to_do(booking_id, day, words):
    before = store.load()
    with pytest.raises(tools.ShopError, match=words):
        tools.move_booking(booking_id, day)
    assert store.load() == before


def test_booking_and_message():
    made = tools.make_booking("Kunle Bassey", "0803 555 0199", "Tecno Spark 10", "battery", "2027-01-13")
    assert made["id"] == "BK-0025"
    tools.message_customer("BK-0025", "See you on Wednesday.")
    assert store.load()["messages"][0]["to"] == "0803 555 0199"
