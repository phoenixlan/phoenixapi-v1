from phoenixRest.models.core.event_brand import EventBrand
from pyramid.paster import get_appsettings
import pytest
import transaction
from phoenixRest.tests.test_app import TestApp
from phoenixRest.models import setup_dbengine, get_tm_session
from phoenixRest.models.core.event import Event
from phoenixRest.models.core.user import User
from phoenixRest.models.core.user_consent import UserConsent, ConsentType
from phoenixRest.models.core.user_personalia import Gender, UserPersonalia
from phoenixRest.models.core.membership_personalia import MembershipPersonalia
from phoenixRest.models.crew.crew import Crew
from phoenixRest.models.crew.position import Position
from phoenixRest.models.crew.position_mapping import PositionMapping
from phoenixRest.models.crew.permission import Permission
from phoenixRest.models.crew.team import Team
from phoenixRest.models.tickets.ticket import Ticket
from phoenixRest.models.tickets.ticket_type import TicketType
from phoenixRest.models.tickets.payment import Payment, PaymentProvider, PaymentState
from phoenixRest.models.tickets.payment_providers.stripe_payment import StripePayment
from phoenixRest.models.tickets.payment_providers.vipps_payment import VippsPayment
from phoenixRest.models.tickets.seatmap import Seatmap
from phoenixRest.models.tickets.row import Row
from phoenixRest.models.tickets.seat import Seat
from phoenixRest import main
from phoenixRest.services.mail import MailService

from datetime import date, datetime, timedelta
from unittest.mock import Mock

import logging
log = logging.getLogger(__name__)

@pytest.fixture(scope='session')
def dbengine():
    engine = setup_dbengine()
    return engine

@pytest.fixture
def tm():
    tm = transaction.TransactionManager(explicit=True)
    tm.begin()
    tm.doom()

    yield tm

    tm.abort()

@pytest.fixture
def db(app, tm):
    log.info("Setting up db session")
    session_factory = app.registry['dbsession_factory']
    return get_tm_session(session_factory, tm)

@pytest.fixture
def redis():
    client = Mock(spec=['set', 'incr'])
    # These tests exercise the endpoints, not the rate-limit thresholds.
    client.incr.return_value = 1
    return client

@pytest.fixture
def app(dbengine, redis):
    return main({}, dbengine=dbengine, redis=redis, **get_appsettings('paste_pytest.ini'))

@pytest.fixture
def sent_emails(monkeypatch):
    messages = []

    def capture_mail(self, to, subject, body):
        messages.append({'to': to, 'subject': subject, 'body': body})

    monkeypatch.setattr(MailService, '_send_mail_impl', capture_mail)
    return messages

@pytest.fixture()
def testapp(app, tm, db):
    return TestApp(app, extra_environ={
        'tm.active': True,
        'tm.manager': tm,
        'app.dbsession': db,
    })

@pytest.fixture
def event_brand(db):
    """Creates an event brand that an event can be associated with"""
    brand = EventBrand("Event brand!", "test@example.com")
    db.add(brand)
    db.flush()
    return brand

@pytest.fixture
def other_event_brand(db):
    brand = EventBrand("Other event brand", "test@example.com")
    db.add(brand)
    db.flush()
    return brand

@pytest.fixture
def other_crew(db, other_event_brand):
    crew = Crew(
        'Other crew', 'Crew belonging to another event brand', '#DEBABE',
        other_event_brand
    )
    db.add(crew)
    db.flush()
    return crew

@pytest.fixture
def other_team(db, other_crew):
    team = Team(other_crew, 'Other team', 'Team belonging to another event brand')
    db.add(team)
    db.flush()
    return team

@pytest.fixture
def other_position(db, other_event_brand):
    position = Position('Other position', 'Position belonging to another event brand')
    position.event_brand = other_event_brand
    db.add(position)
    db.flush()
    return position

@pytest.fixture
def other_ticket_type(db, other_event_brand):
    ticket_type = TicketType(
        'Other ticket type', 100, 'Ticket type belonging to another event brand',
        True, True, True
    )
    ticket_type.event_brand = other_event_brand
    db.add(ticket_type)
    db.flush()
    return ticket_type

@pytest.fixture
def testcrew(db, event_brand):
    crew = Crew(
        'Test crew', 'Crew created for tests', '#DEBABE', event_brand
    )
    db.add(crew)
    db.flush()
    return crew

@pytest.fixture
def testteam(db, testcrew):
    team = Team(testcrew, 'Test team', 'Team created for tests')
    db.add(team)
    db.flush()
    return team

def _create_user(db, email, firstname, lastname, phone):
    user = User(email)
    user.set_password('sixcharacters')
    user.user_personalia = UserPersonalia(
        user, firstname, lastname,
        date(1998, 3, 27), Gender.male, phone
    )
    db.add(user)
    db.flush()
    return user

@pytest.fixture
def user_without_personalia(db):
    user = User('personalia@example.com')
    user.set_password('sixcharacters')
    db.add(user)
    db.flush()
    return user

@pytest.fixture
def user_personalia(db, user_without_personalia):
    personalia = UserPersonalia(
        user_without_personalia, 'Alex', 'Example',
        date(1998, 3, 27), Gender.male, '91234567'
    )
    personalia.guardian_phone = '97654321'
    db.add(personalia)
    db.flush()
    return personalia

def _add_crew_position(db, user, testcrew, testteam=None):
    position = Position(None, None)
    position.crew = testcrew
    position.team = testteam
    position.event_brand = testcrew.event_brand
    db.add(PositionMapping(user, position))
    db.flush()

def _create_scoped_permission_user(db, event, permission, firstname, email):
    user = _create_user(db, email, firstname, 'User', '99999999')
    position = Position('%s position' % permission, 'Position used by tests')
    position.event_brand = event.event_brand
    db.add(Permission(position, permission, None))
    db.add(PositionMapping(user, position, event))
    db.flush()
    return user

@pytest.fixture
def crew_user_without_personalia(db, user_without_personalia, testcrew):
    _add_crew_position(db, user_without_personalia, testcrew)
    return user_without_personalia

@pytest.fixture
def admin_user(db, testcrew):
    user = _create_user(
        db, 'fixture-admin@example.com',
        'Fixture', 'Admin', '98643254'
    )
    admin_position = db.query(Position).filter(Position.name == 'Superadmin').one()
    db.add(PositionMapping(user, admin_position))
    _add_crew_position(db, user, testcrew)
    return user

@pytest.fixture
def greg_user(db, testcrew, testteam):
    user = _create_user(db, 'greg@example.com', 'Greg', 'Gregsson', '99999999')
    _add_crew_position(db, user, testcrew, testteam)
    return user

@pytest.fixture
def jeff_user(db, testcrew, testteam):
    user = _create_user(db, 'jeff@example.com', 'Jeff', 'Jefferson', '99999999')
    _add_crew_position(db, user, testcrew, testteam)
    return user

@pytest.fixture
def adam_user(db):
    return _create_user(db, 'adam@example.com', 'Adam', 'Adamson', '99999999')

@pytest.fixture
def adam_event_notification_consent(db, adam_user):
    consent = UserConsent(adam_user, ConsentType.event_notification, 'test')
    db.add(consent)
    db.flush()
    return consent

@pytest.fixture
def ticket_admin_user(db, upcoming_event):
    return _create_scoped_permission_user(
        db, upcoming_event, 'ticket_admin', 'ticketadmin',
        'ticketadmin@example.com'
    )

@pytest.fixture
def hr_admin_user(db, upcoming_event):
    return _create_scoped_permission_user(
        db, upcoming_event, 'hr_admin', 'hradmin', 'hradmin@example.com'
    )

@pytest.fixture
def brand_admin_user(db, upcoming_event):
    return _create_scoped_permission_user(
        db, upcoming_event, 'admin', 'brandadmin', 'brandadmin@example.com'
    )

@pytest.fixture
def ticket_audit_user(db, upcoming_event):
    return _create_scoped_permission_user(
        db, upcoming_event, 'ticket_audit', 'ticketaudit', 'ticketaudit@example.com'
    )

@pytest.fixture
def ticketsale_ongoing_brand_admin_user(db, ticketsale_ongoing_event):
    """Brand admin mapped to the ticketsale ongoing event, which becomes the
    brand's current event when it exists, so its roles end up in the token"""
    return _create_scoped_permission_user(
        db, ticketsale_ongoing_event, 'admin', 'ongoingbrandadmin',
        'ongoingbrandadmin@example.com'
    )

@pytest.fixture
def chief_user(db, upcoming_event, testcrew):
    user = _create_user(
        db, 'chief@example.com', 'Chief', 'User', '99999999'
    )
    position = Position(None, None)
    position.event_brand = upcoming_event.event_brand
    position.crew = testcrew
    position.chief = True
    db.add(PositionMapping(user, position, upcoming_event))
    db.flush()
    return user

@pytest.fixture
def brand_position(db, event_brand):
    position = Position('Brand position', 'Position without a crew')
    position.event_brand = event_brand
    db.add(position)
    db.flush()
    return position

@pytest.fixture
def admin_token(testapp, admin_user):
    privileged_token, refresh = testapp.auth_get_tokens(admin_user.email, 'sixcharacters')
    return privileged_token

@pytest.fixture
def brand_admin_token(testapp, brand_admin_user):
    privileged_token, refresh = testapp.auth_get_tokens(brand_admin_user.email, 'sixcharacters')
    return privileged_token

@pytest.fixture
def ticket_audit_token(testapp, ticket_audit_user):
    privileged_token, refresh = testapp.auth_get_tokens(ticket_audit_user.email, 'sixcharacters')
    return privileged_token

@pytest.fixture
def upcoming_event(db, event_brand):
    """Creates an event that has not yet happened, but where ticketsale hasn't started yet"""

    event_start = datetime.now() + timedelta(days=62)
    event_end = datetime.now() + timedelta(days=65)
    event_booking = datetime.now() + timedelta(days=30)

    e = Event("Test event", event_start, event_end, event_booking, 3600, 1800, {}, None, None, None, None, None, event_brand)
    db.add(e)
    db.flush()
    return e

@pytest.fixture
def upcoming_event_seatmap(db, upcoming_event):
    """Creates a seatmap for the upcoming event with one unrestricted row of two seats"""
    seatmap = Seatmap('Test seatmap', 'Seatmap created for tests')
    seatmap.event_brand = upcoming_event.event_brand
    row = Row(1, 10, 10, False, seatmap, None, None)
    db.add_all([seatmap, row, Seat(1, row), Seat(2, row)])
    upcoming_event.seatmap = seatmap
    db.flush()
    return seatmap

@pytest.fixture
def earlier_upcoming_event(db, event_brand):
    """Creates an event that ends before the one upcoming_event creates, making it the
    current event of the brand. Ticket sale has not started yet"""

    event_start = datetime.now() + timedelta(days=20)
    event_end = datetime.now() + timedelta(days=22)
    event_booking = datetime.now() + timedelta(days=2)

    e = Event("Earlier event", event_start, event_end, event_booking, 3600, 30, {}, None, None, None, None, None, event_brand)
    db.add(e)
    db.flush()
    return e

@pytest.fixture
def later_upcoming_event(db, event_brand):
    """Creates an event far into the future, well after every other event fixture"""

    event_start = datetime.now() + timedelta(days=300)
    event_end = datetime.now() + timedelta(days=303)
    event_booking = datetime.now() + timedelta(days=250)

    e = Event("Later event", event_start, event_end, event_booking, 3600, 30, {}, None, None, None, None, None, event_brand)
    db.add(e)
    db.flush()
    return e

@pytest.fixture
def previous_event(db, event_brand):
    """Creates an event that has already happened"""

    event_start = datetime.now() - timedelta(days=65)
    event_end = datetime.now() - timedelta(days=62)
    event_booking = datetime.now() - timedelta(days=95)

    e = Event("Previous event", event_start, event_end, event_booking, 3600, 1800, {}, None, None, None, None, None, event_brand)
    db.add(e)
    db.flush()
    return e

@pytest.fixture
def ancient_event(db, event_brand):
    """Creates an event that happened long enough ago to be outside every cleanup period"""

    event_start = datetime.now() - timedelta(days=365*5 + 3)
    event_end = datetime.now() - timedelta(days=365*5)
    event_booking = datetime.now() - timedelta(days=365*5 + 30)

    e = Event("Ancient event", event_start, event_end, event_booking, 3600, 1800, {}, None, None, None, None, None, event_brand)
    db.add(e)
    db.flush()
    return e

@pytest.fixture
def other_upcoming_event(db, other_event_brand):
    event_start = datetime.now() + timedelta(days=62)
    event_end = datetime.now() + timedelta(days=65)
    event_booking = datetime.now() + timedelta(days=30)

    event = Event("Other upcoming event", event_start, event_end, event_booking, 3600, 1800, {}, None, None, None, None, None, other_event_brand)
    db.add(event)
    db.flush()
    return event

@pytest.fixture
def ticketsale_ongoing_event(db, event_brand):
    """Creates an event that has not yet happened, where the ticket sale is currently ongoing"""

    event_start = datetime.now() + timedelta(days=10)
    event_end = datetime.now() + timedelta(days=13)
    event_booking = datetime.now()

    e = Event("Test event(Ticket sale ongoing)", event_start, event_end, event_booking, 3600, 1800, {}, None, None, None, None, None, event_brand)
    db.add(e)
    db.flush()
    return e

@pytest.fixture
def ongoing_ticket_types(db, testapp, ticketsale_ongoing_event, admin_token):
    """Adds existing ticket types to the current event (ticketsale ongoing)"""

    all_ticket_types = testapp.get('/ticketType', headers=dict({
        'Authorization': "Bearer " + admin_token
    }), status=200).json_body

    for ticket_type in all_ticket_types:
        ticket_type_model = db.query(TicketType).filter(
            TicketType.uuid == ticket_type['uuid']
        ).one()
        ticket_type_model.event_brand = ticketsale_ongoing_event.event_brand
        testapp.put_json('/event/%s/ticket_type_mapping' % ticketsale_ongoing_event.uuid, dict({
            'ticket_type_uuid': ticket_type['uuid'],
            'sales_cap_groups': [],
            'sales_cap': 400
        }), headers=dict({
            'Authorization': "Bearer " + admin_token
        }), status=200)
    
    
@pytest.fixture
def ticket_types(db, testapp, upcoming_event, admin_token):
    """Adds existing ticket types to the _upcoming event_ (sale not ongoing)"""

    all_ticket_types = testapp.get('/ticketType', headers=dict({
        'Authorization': "Bearer " + admin_token
    }), status=200).json_body

    for ticket_type in all_ticket_types:
        ticket_type_model = db.query(TicketType).filter(
            TicketType.uuid == ticket_type['uuid']
        ).one()
        ticket_type_model.event_brand = upcoming_event.event_brand
        testapp.put_json('/event/%s/ticket_type_mapping' % upcoming_event.uuid, dict({
            'ticket_type_uuid': ticket_type['uuid'],
            'sales_cap_groups': [],
            'sales_cap': 400
        }), headers=dict({
            'Authorization': "Bearer " + admin_token
        }), status=200)

@pytest.fixture
def vipps_vestibyle_ticket_type(db, event_brand):
    ticket_type = TicketType('Vestibyle', 100, 'Test ticket', True, True, True)
    ticket_type.event_brand = event_brand
    db.add(ticket_type)
    db.flush()
    return ticket_type

@pytest.fixture
def vipps_multisal_ticket_type(db, event_brand):
    ticket_type = TicketType('Multisal', 200, 'Test ticket', True, True, True)
    ticket_type.event_brand = event_brand
    db.add(ticket_type)
    db.flush()
    return ticket_type

@pytest.fixture
def vipps_long_ticket_type(db, event_brand):
    ticket_type = TicketType(
        "Weird long ticket type. it's a very long name. How long? Too long!",
        20, 'Test item', False, False, False
    )
    ticket_type.event_brand = event_brand
    db.add(ticket_type)
    db.flush()
    return ticket_type

@pytest.fixture
def membership_ticket_type(db, ticket_types):
    """A ticket type on the upcoming event that grants membership"""
    ticket_type = db.query(TicketType).filter(TicketType.name == 'Gratis').one()
    ticket_type.grants_membership = True
    return ticket_type

@pytest.fixture
def non_membership_ticket_type(db, ticket_types):
    """A ticket type on the upcoming event that does not grant membership"""
    ticket_type = db.query(TicketType).filter(TicketType.name == 'Multisal').one()
    ticket_type.grants_membership = False
    return ticket_type

@pytest.fixture
def free_ticket_type(db, ticket_types):
    """A ticket type on the upcoming event that costs nothing and does not grant membership"""
    ticket_type = db.query(TicketType).filter(TicketType.name == 'Gratis').one()
    ticket_type.grants_membership = False
    return ticket_type

@pytest.fixture
def non_transferable_ticket_type(db, upcoming_event):
    """A ticket type on the upcoming event's brand that cannot be transferred"""
    ticket_type = TicketType(
        'Non-transferable ticket', 100, 'Ticket type that cannot be transferred',
        True, True, True
    )
    ticket_type.transferable = False
    ticket_type.event_brand = upcoming_event.event_brand
    db.add(ticket_type)
    db.flush()
    return ticket_type

def _create_ticket(db, owner, ticket_type, event):
    ticket = Ticket(owner, None, ticket_type, event)
    db.add(ticket)
    db.flush()
    return ticket

@pytest.fixture
def jeff_membership_ticket(db, jeff_user, membership_ticket_type, upcoming_event):
    return _create_ticket(db, jeff_user, membership_ticket_type, upcoming_event)

@pytest.fixture
def adam_membership_ticket(db, adam_user, membership_ticket_type, upcoming_event):
    return _create_ticket(db, adam_user, membership_ticket_type, upcoming_event)

@pytest.fixture
def greg_non_membership_ticket(db, greg_user, non_membership_ticket_type, upcoming_event):
    return _create_ticket(db, greg_user, non_membership_ticket_type, upcoming_event)

@pytest.fixture
def jeff_non_transferable_ticket(db, jeff_user, non_transferable_ticket_type, upcoming_event):
    return _create_ticket(db, jeff_user, non_transferable_ticket_type, upcoming_event)

def _create_paid_payment(db, buyer, provider, ticket_type, event):
    """Creates a payment that has gone all the way through to minted tickets, with two tickets"""
    payment = Payment(buyer, provider, ticket_type.price * 2, event)
    payment.state = PaymentState.tickets_minted
    db.add(payment)
    db.add_all([Ticket(buyer, payment, ticket_type, event), Ticket(buyer, payment, ticket_type, event)])
    db.flush()
    return payment

@pytest.fixture
def jeff_stripe_payment(db, jeff_user, non_membership_ticket_type, upcoming_event):
    """A stripe payment by jeff for two refundable tickets"""
    payment = _create_paid_payment(db, jeff_user, PaymentProvider.stripe, non_membership_ticket_type, upcoming_event)
    db.add(StripePayment(payment, 'pi_test'))
    db.flush()
    return payment

@pytest.fixture
def jeff_vipps_payment(db, jeff_user, non_membership_ticket_type, upcoming_event):
    """A vipps payment by jeff for two refundable tickets"""
    payment = _create_paid_payment(db, jeff_user, PaymentProvider.vipps, non_membership_ticket_type, upcoming_event)
    vipps_payment = VippsPayment(payment)
    vipps_payment.order_id = vipps_payment.slug
    db.add(vipps_payment)
    db.flush()
    return payment

@pytest.fixture
def jeff_membership_personalia(db, jeff_user):
    personalia = MembershipPersonalia(jeff_user, '1. Mann. Co rd', '1395', 'no')
    db.add(personalia)
    db.flush()
    return personalia

@pytest.fixture
def admin_membership_personalia(db, admin_user):
    personalia = MembershipPersonalia(admin_user, '1. Mann. Co rd', '1395', 'no')
    db.add(personalia)
    db.flush()
    return personalia
