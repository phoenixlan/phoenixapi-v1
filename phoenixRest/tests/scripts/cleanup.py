from phoenixRest.models.core.membership_personalia import MembershipPersonalia
from phoenixRest.models.crew.position_mapping import PositionMapping
from phoenixRest.models.tickets.ticket import Ticket
from phoenixRest.scripts.cleanup import find_stale_personalia, CREW_PERIOD, TICKET_PERIOD

from datetime import datetime


def test_old_ticket_holder_loses_all_personalia(db, adam_user, vipps_vestibyle_ticket_type, ancient_event):
    """A user who only held tickets long ago loses both membership and user personalia"""
    db.add(Ticket(adam_user, None, vipps_vestibyle_ticket_type, ancient_event))
    membership_personalia = MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no')
    db.add(membership_personalia)
    db.flush()
    membership_personalia.modified = ancient_event.end_time
    adam_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    membership_rows, user_rows = find_stale_personalia(db, datetime.now() - CREW_PERIOD, datetime.now() - TICKET_PERIOD)

    assert len(membership_rows) == 1
    assert membership_rows[0] == membership_personalia
    assert len(user_rows) == 1
    assert user_rows[0] == adam_user.user_personalia


def test_recent_ticket_holder_keeps_personalia(db, adam_user, vipps_vestibyle_ticket_type, previous_event, ancient_event):
    """A user with a ticket for a recent event keeps all personalia"""
    db.add(Ticket(adam_user, None, vipps_vestibyle_ticket_type, previous_event))
    membership_personalia = MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no')
    db.add(membership_personalia)
    db.flush()
    membership_personalia.modified = ancient_event.end_time
    adam_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    membership_rows, user_rows = find_stale_personalia(db, datetime.now() - CREW_PERIOD, datetime.now() - TICKET_PERIOD)

    assert len(membership_rows) == 0
    assert len(user_rows) == 0


def test_old_crew_keeps_user_personalia(db, adam_user, brand_position, ancient_event):
    """A user who was crew long ago loses membership personalia, but keeps user personalia"""
    db.add(PositionMapping(adam_user, brand_position, ancient_event))
    membership_personalia = MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no')
    db.add(membership_personalia)
    db.flush()
    membership_personalia.modified = ancient_event.end_time
    adam_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    membership_rows, user_rows = find_stale_personalia(db, datetime.now() - CREW_PERIOD, datetime.now() - TICKET_PERIOD)

    assert len(membership_rows) == 1
    assert membership_rows[0] == membership_personalia
    assert len(user_rows) == 0


def test_permanent_crew_keeps_personalia(db, jeff_user, jeff_membership_personalia, ancient_event):
    """A position mapping without an event counts as current crew"""
    jeff_membership_personalia.modified = ancient_event.end_time
    jeff_user.user_personalia.modified = ancient_event.end_time
    db.flush()

    membership_rows, user_rows = find_stale_personalia(db, datetime.now() - CREW_PERIOD, datetime.now() - TICKET_PERIOD)

    assert len(membership_rows) == 0
    assert len(user_rows) == 0


def test_recently_modified_personalia_is_kept(db, adam_user):
    """A user who recently registered but has no tickets yet keeps all personalia"""
    db.add(MembershipPersonalia(adam_user, '1. Mann. Co rd', '1395', 'no'))
    db.flush()

    membership_rows, user_rows = find_stale_personalia(db, datetime.now() - CREW_PERIOD, datetime.now() - TICKET_PERIOD)

    assert len(membership_rows) == 0
    assert len(user_rows) == 0
