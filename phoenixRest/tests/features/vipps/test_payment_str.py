from phoenixRest.features.payment.vipps import _get_payment_str

from phoenixRest.models.tickets.store_session import StoreSession
from phoenixRest.models.tickets.store_session_cart_entry import StoreSessionCartEntry

from phoenixRest.models.tickets.payment import Payment, PaymentProvider

def test_normal_payment_singular_str(db, upcoming_event, jeff_user, vipps_vestibyle_ticket_type):
    user = jeff_user
    store_session = StoreSession(user, 1000, upcoming_event)

    vestibyle = vipps_vestibyle_ticket_type

    # Create cart entry
    store_session.cart_entries.append(StoreSessionCartEntry(vestibyle, 1))

    # Create payment
    payment = Payment(user, PaymentProvider.vipps, store_session.get_total(), upcoming_event)
    # A payment is added later and need not be bound to store session apparently.
    # TODO: Maybe store session should be in the constructor?
    payment.store_session = store_session
    db.add(payment)

    payment_str = _get_payment_str(payment)

    assert payment_str == "1 Vestibyle-billett"

def test_normal_payment_plural_str(db, upcoming_event, jeff_user, vipps_vestibyle_ticket_type):
    user = jeff_user
    store_session = StoreSession(user, 1000, upcoming_event)

    vestibyle = vipps_vestibyle_ticket_type

    # Create cart entry
    store_session.cart_entries.append(StoreSessionCartEntry(vestibyle, 2))

    # Create payment
    payment = Payment(user, PaymentProvider.vipps, store_session.get_total(), upcoming_event)
    # A payment is added later and need not be bound to store session apparently.
    # TODO: Maybe store session should be in the constructor?
    payment.store_session = store_session
    db.add(payment)

    payment_str = _get_payment_str(payment)

    assert payment_str == "2 Vestibyle-billetter"

def test_long_payment_str(db, upcoming_event, jeff_user, vipps_vestibyle_ticket_type,
                          vipps_multisal_ticket_type, vipps_long_ticket_type):
    user = jeff_user
    store_session = StoreSession(user, 1000, upcoming_event)

    vestibyle = vipps_vestibyle_ticket_type
    multisal = vipps_multisal_ticket_type
    weirdType = vipps_long_ticket_type

    # Create cart entry
    store_session.cart_entries.append(StoreSessionCartEntry(vestibyle, 2))
    store_session.cart_entries.append(StoreSessionCartEntry(multisal, 3))
    store_session.cart_entries.append(StoreSessionCartEntry(weirdType, 7))

    # Create payment
    payment = Payment(user, PaymentProvider.vipps, store_session.get_total(), upcoming_event)
    # A payment is added later and need not be bound to store session apparently.
    # TODO: Maybe store session should be in the constructor?
    payment.store_session = store_session
    db.add(payment)

    payment_str = _get_payment_str(payment)

    assert payment_str == "5 billetter, 7 annet"
