"""Puts the shop's bookings back to the start:  uv run python -m shop.reset"""

from shop import store

if __name__ == "__main__":
    store.reset()
    print("The bookings are back to the start.")
