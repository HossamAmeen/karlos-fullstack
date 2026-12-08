from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.services.models import Service
from apps.services.pricing import (
    apply_discount,
    compute_line_subtotal,
    round_invoice_total,
)


@pytest.mark.parametrize(
    ("method", "unit_price", "quantity", "length", "width", "expected"),
    [
        (Service.CostMethod.FIXED, "100.00", None, None, None, Decimal("100.00")),
        (Service.CostMethod.QUANTITY, "10.00", "3", None, None, Decimal("30.00")),
        (Service.CostMethod.TWO_DIMENSIONS, "5.00", None, "200", "300", Decimal("50.00")),
        (Service.CostMethod.ONE_DIMENSION, "4.00", None, None, "500", Decimal("100.00")),
        # 200cm x 100cm = 2 m2
        (Service.CostMethod.ONE_DIMENSION, "10.00", None, "200", "100", Decimal("20.00")),
    ],
)
def test_compute_line_subtotal(
    method, unit_price, quantity, length, width, expected
) -> None:
    result = compute_line_subtotal(
        cost_method=method,
        unit_price=Decimal(unit_price),
        quantity=None if quantity is None else Decimal(quantity),
        length=None if length is None else Decimal(length),
        width=None if width is None else Decimal(width),
    )
    assert result == expected


def test_quantity_requires_positive_quantity() -> None:
    with pytest.raises(ValidationError):
        compute_line_subtotal(
            cost_method=Service.CostMethod.QUANTITY,
            unit_price=Decimal("10"),
            quantity=Decimal("0"),
        )


def test_discount_cannot_exceed_amount() -> None:
    with pytest.raises(ValidationError):
        apply_discount(
            amount=Decimal("10.00"),
            discount=Decimal("11.00"),
            field="discount_amount",
        )


def test_apply_discount_ok() -> None:
    assert apply_discount(
        amount=Decimal("10.00"),
        discount=Decimal("2.50"),
        field="discount_amount",
    ) == Decimal("7.50")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Step 1: the fraction goes to the nearest whole unit.
        ("9.60", Decimal("10.00")),
        ("9.20", Decimal("10.00")),
        ("95.20", Decimal("95.00")),
        ("95.60", Decimal("100.00")),
        ("94.50", Decimal("95.00")),
        # Step 2: whole units round up to the next multiple of 5.
        ("93.00", Decimal("95.00")),
        ("97.00", Decimal("100.00")),
        ("95.00", Decimal("95.00")),
        ("100.00", Decimal("100.00")),
        ("1.00", Decimal("5.00")),
        ("0.00", Decimal("0.00")),
        ("1110.40", Decimal("1110.00")),
        ("1110.60", Decimal("1115.00")),
    ],
)
def test_round_invoice_total(raw: str, expected: Decimal) -> None:
    assert round_invoice_total(Decimal(raw)) == expected


def test_round_invoice_total_is_idempotent() -> None:
    once = round_invoice_total(Decimal("93.40"))
    assert round_invoice_total(once) == once
