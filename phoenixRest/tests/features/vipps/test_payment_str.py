import pytest

from phoenixRest.features.payment.vipps import _get_payment_str
from phoenixRest.models.tickets.store_session import StoreSession
from phoenixRest.models.tickets.store_session_cart_entry import StoreSessionCartEntry
from phoenixRest.models.tickets.payment import Payment, PaymentProvider


@pytest.mark.parametrize('quantity, expected', [
    (1, '1 Vestibyle-billett'),
    (2, '2 Vestibyle-billetter'),
])
def test_normal_payment_str(
        db, upcoming_event, jeff_user, vipps_vestibyle_ticket_type, quantity, expected):
    """Ensures the payment description uses the correct singular or plural form."""
    store_session = StoreSession(jeff_user, 1000, upcoming_event)
    store_session.cart_entries.append(
        StoreSessionCartEntry(vipps_vestibyle_ticket_type, quantity)
    )
    payment = Payment(jeff_user, PaymentProvider.vipps, store_session.get_total(), upcoming_event)
    payment.store_session = store_session
    db.add(payment)

    payment_str = _get_payment_str(payment)

    assert payment_str == expected


def test_long_payment_str(db, upcoming_event, jeff_user, vipps_vestibyle_ticket_type,
                          vipps_multisal_ticket_type, vipps_long_ticket_type):
    """Ensures an oversized payment description summarizes tickets and other items."""
    store_session = StoreSession(jeff_user, 1000, upcoming_event)
    store_session.cart_entries.append(StoreSessionCartEntry(vipps_vestibyle_ticket_type, 2))
    store_session.cart_entries.append(StoreSessionCartEntry(vipps_multisal_ticket_type, 3))
    store_session.cart_entries.append(StoreSessionCartEntry(vipps_long_ticket_type, 7))
    payment = Payment(jeff_user, PaymentProvider.vipps, store_session.get_total(), upcoming_event)
    payment.store_session = store_session
    db.add(payment)

    payment_str = _get_payment_str(payment)

    assert payment_str == "5 billetter, 7 annet"
