"""The permission policy: may this call run, must a person say yes, or never?"""

READ_ONLY = {"find_bookings", "read_note", "list_notes"}
OWN_NOTES = {"save_note"}
NEEDS_A_PERSON = {"make_booking", "move_booking", "message_customer"}


def decide(name, arguments):
    """Returns "allow", "ask" or "deny". A tool that is not listed is denied."""
    if name in READ_ONLY or name in OWN_NOTES:
        return "allow"
    if name in NEEDS_A_PERSON:
        return "ask"
    return "deny"
