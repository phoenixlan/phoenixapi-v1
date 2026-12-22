from phoenixRest.models.core.membership_personalia import MembershipPersonalia
from phoenixRest.models.crew.position_mapping import PositionMapping
from phoenixRest.models.tickets.ticket import Ticket
from phoenixRest.scripts.cleanup import find_stale_personalia, CREW_PERIOD, TICKET_PERIOD

from datetime import datetime


def test_old_ticket_holder_loses_all_personalia(db, adam_user, vipps_vestibyle_ticket_type, ancient_event):
    """Ensures cleanup selects both personalia records for an inactive ticket holder."""
    db.add(Ticket(adam_user, None, vipps_vestibyle_ticket_type, ancient_event))
    membership_personalia = MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no')
    db.add(membership_personalia)
    db.flush()
    membership_personalia.modified = ancient_event.end_time
    adam_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    now = datetime.now()

    membership_rows, user_rows = find_stale_personalia(
        db, now - CREW_PERIOD, now - TICKET_PERIOD
    )

    assert membership_rows == [membership_personalia]
    assert user_rows == [adam_user.user_personalia]


def test_recent_ticket_holder_keeps_personalia(db, adam_user, vipps_vestibyle_ticket_type, previous_event, ancient_event):
    """Ensures cleanup keeps personalia for a recent ticket holder."""
    db.add(Ticket(adam_user, None, vipps_vestibyle_ticket_type, previous_event))
    membership_personalia = MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no')
    db.add(membership_personalia)
    db.flush()
    membership_personalia.modified = ancient_event.end_time
    adam_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    now = datetime.now()

    membership_rows, user_rows = find_stale_personalia(
        db, now - CREW_PERIOD, now - TICKET_PERIOD
    )

    assert membership_rows == []
    assert user_rows == []


def test_old_crew_keeps_user_personalia(db, adam_user, brand_position, ancient_event):
    """Ensures cleanup selects only membership personalia for former crew."""
    db.add(PositionMapping(adam_user, brand_position, ancient_event))
    membership_personalia = MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no')
    db.add(membership_personalia)
    db.flush()
    membership_personalia.modified = ancient_event.end_time
    adam_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    now = datetime.now()

    membership_rows, user_rows = find_stale_personalia(
        db, now - CREW_PERIOD, now - TICKET_PERIOD
    )

    assert membership_rows == [membership_personalia]
    assert user_rows == []


def test_permanent_crew_keeps_personalia(db, jeff_user, jeff_membership_personalia, ancient_event):
    """Ensures a permanent crew position protects both personalia records from cleanup."""
    jeff_membership_personalia.modified = ancient_event.end_time
    jeff_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    now = datetime.now()

    membership_rows, user_rows = find_stale_personalia(
        db, now - CREW_PERIOD, now - TICKET_PERIOD
    )

    assert membership_rows == []
    assert user_rows == []


def test_recently_modified_personalia_is_kept(db, adam_user):
    """Ensures recently modified personalia is kept without any tickets or crew positions."""
    db.add(MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no'))
    db.flush()

    now = datetime.now()

    membership_rows, user_rows = find_stale_personalia(
        db, now - CREW_PERIOD, now - TICKET_PERIOD
    )

    assert membership_rows == []
    assert user_rows == []
