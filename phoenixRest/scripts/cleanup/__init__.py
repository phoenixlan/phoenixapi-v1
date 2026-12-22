"""Deletes personalia belonging to users that are no longer active.

A user is inactive if they have not owned a ticket for an event within TICKET_PERIOD.
Inactive users lose their membership personalia, whether or not they are crew. Inactive
users who have never been crew also lose their user personalia - having held tickets in
the past is not a reason to keep it.

Expired e-mail login challenges and audit log entries older than AUDIT_LOG_PERIOD are
deleted as well."""
import argparse
import sys
import transaction

from datetime import datetime, timedelta

from pyramid.paster import bootstrap, setup_logging

from sqlalchemy import select

from phoenixRest.models import get_tm_session
from phoenixRest.models.core.audit_log import AuditLog
from phoenixRest.models.core.event import Event
from phoenixRest.models.core.email_login_challenge import EmailLoginChallenge, CHALLENGE_VALIDITY_MINUTES
from phoenixRest.models.core.membership_personalia import MembershipPersonalia
from phoenixRest.models.core.user_personalia import UserPersonalia
from phoenixRest.models.crew.position_mapping import PositionMapping
from phoenixRest.models.tickets.ticket import Ticket

import logging
log = logging.getLogger(__name__)

# How long since the last ticket before a user is no longer considered a participant
TICKET_PERIOD = timedelta(days=365*2)
# How long audit log entries are kept
AUDIT_LOG_PERIOD = timedelta(days=365)


def parse_args(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument(
        'config_uri',
        help='Configuration file, e.g., development.ini',
    )
    parser.add_argument('--dry', action='store_true', help='Only log what would be deleted')
    return parser.parse_args(argv[1:])


def find_stale_personalia(db, ticket_cutoff):
    """Returns (membership personalia, user personalia) that should be deleted.
    Personalia modified after ticket_cutoff is kept, so users who recently registered
    but have not bought a ticket yet keep their data"""
    ever_crew = select(PositionMapping.user_uuid)

    recent_ticket = select(Ticket.owner_uuid) \
        .join(Event, Event.uuid == Ticket.event_uuid) \
        .where(Event.end_time >= ticket_cutoff)

    membership_personalia = db.query(MembershipPersonalia).filter(
        MembershipPersonalia.user_uuid.not_in(recent_ticket),
        MembershipPersonalia.modified < ticket_cutoff
    ).all()

    user_personalia = db.query(UserPersonalia).filter(
        UserPersonalia.user_uuid.not_in(ever_crew),
        UserPersonalia.user_uuid.not_in(recent_ticket),
        UserPersonalia.modified < ticket_cutoff
    ).all()

    return membership_personalia, user_personalia


def main(argv=sys.argv):
    args = parse_args(argv)
    setup_logging(args.config_uri)
    env = bootstrap(args.config_uri)

    now = datetime.now()
    ticket_cutoff = now - TICKET_PERIOD
    log.info("Ticket cutoff: %s" % ticket_cutoff)

    with transaction.manager:
        db = get_tm_session(env['registry']['dbsession_factory'], transaction.manager)

        membership_personalia, user_personalia = find_stale_personalia(db, ticket_cutoff)

        for personalia in membership_personalia:
            log.info("Stale membership personalia for user %s" % personalia.user_uuid)
        for personalia in user_personalia:
            log.info("Stale user personalia for user %s" % personalia.user_uuid)

        expired_challenges = db.query(EmailLoginChallenge).filter(
            EmailLoginChallenge.created < now - timedelta(minutes=CHALLENGE_VALIDITY_MINUTES)
        )

        old_audit_logs = db.query(AuditLog).filter(
            AuditLog.created < now - AUDIT_LOG_PERIOD
        )

        log.info("Found %d membership personalia, %d user personalia, %d expired e-mail challenges and %d old audit log entries to delete" % (len(membership_personalia), len(user_personalia), expired_challenges.count(), old_audit_logs.count()))

        if args.dry:
            log.info("Dry run, nothing deleted")
            return

        for personalia in membership_personalia + user_personalia:
            db.delete(personalia)
        expired_challenges.delete()
        old_audit_logs.delete()
        log.info("Deleted stale personalia, expired e-mail challenges and old audit log entries")
