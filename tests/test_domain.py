import pytest

from app.domain.delivery import Delivery, DeliveryStatus, Priority


@pytest.mark.parametrize(
    ("current", "next_status", "expected"),
    [
        (DeliveryStatus.PENDING, DeliveryStatus.ASSIGNED, True),
        (DeliveryStatus.PENDING, DeliveryStatus.DELIVERED, False),
        (DeliveryStatus.ASSIGNED, DeliveryStatus.IN_TRANSIT, True),
        (DeliveryStatus.IN_TRANSIT, DeliveryStatus.DELIVERED, True),
        (DeliveryStatus.DELIVERED, DeliveryStatus.CANCELLED, False),
        (DeliveryStatus.CANCELLED, DeliveryStatus.PENDING, False),
        (DeliveryStatus.ASSIGNED, DeliveryStatus.ASSIGNED, True),
    ],
)
def test_delivery_can_transition_to(current, next_status, expected):
    delivery = Delivery(
        id="1",
        customer_id="c",
        pickup_address="a",
        dropoff_address="b",
        status=current,
        priority=Priority.STANDARD,
        created_at=None,
        updated_at=None,
    )
    assert delivery.can_transition_to(next_status) is expected


def test_delivery_status_is_valid():
    assert DeliveryStatus.is_valid(DeliveryStatus.PENDING)
    assert not DeliveryStatus.is_valid("bogus")


def test_priority_is_valid():
    assert Priority.is_valid(Priority.EXPRESS)
    assert not Priority.is_valid("overnight")
