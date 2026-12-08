from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError

from apps.services.models import Service

TWO = Decimal("0.01")
ONE = Decimal("1")
CM_PER_METER = Decimal("100")
AREA_DIVISOR = Decimal("10000")
#: Invoice totals are billed in whole steps of this size (5 ج.م).
TOTAL_STEP = Decimal("5")


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(TWO)


def round_invoice_total(value: Decimal) -> Decimal:
    """Round an invoice total to a billable amount.

    Two steps, in this order:

    1. drop the fraction to the nearest whole unit (9.6 -> 10, 9.2 -> 9);
    2. round that whole unit **up** to the next multiple of
       :data:`TOTAL_STEP` (93 -> 95, 97 -> 100, 95 -> 95).

    Step 1 happens first on purpose: 95.20 bills as 95, not 100.
    """
    if value <= 0:
        return quantize_money(Decimal("0"))
    whole = value.quantize(ONE, rounding=ROUND_HALF_UP)
    steps = (whole / TOTAL_STEP).to_integral_value(rounding=ROUND_CEILING)
    return quantize_money(steps * TOTAL_STEP)


def compute_line_subtotal(
    *,
    cost_method: str,
    unit_price: Decimal,
    quantity: Decimal | None = None,
    length: Decimal | None = None,
    width: Decimal | None = None,
    measure: Decimal | None = None,
) -> Decimal:
    """Pure pricing engine - server source of truth for line amounts before item
    discount.

    ``length`` / ``width`` are in centimetres and converted to metres here;
    ``measure`` is already in metres.
    """
    if unit_price < 0:
        raise ValidationError({"unit_price": "Unit price must be >= 0."})

    if cost_method == Service.CostMethod.FIXED:
        return quantize_money(unit_price)

    if cost_method == Service.CostMethod.QUANTITY:
        if quantity is None:
            raise ValidationError(
                {"quantity": "Quantity is required for quantity pricing."}
            )
        if quantity <= 0:
            raise ValidationError({"quantity": "Quantity must be greater than 0."})
        return quantize_money(unit_price * quantity)

    is_dimensional = cost_method in (
        Service.CostMethod.ONE_DIMENSION,
        "area",
        Service.CostMethod.TWO_DIMENSIONS,
        "perimeter",
    )
    if is_dimensional and measure is not None:
        if measure < 0:
            raise ValidationError({"measure": "Measure must be >= 0."})
        return quantize_money(unit_price * measure)

    if cost_method in (Service.CostMethod.ONE_DIMENSION, "area"):
        dim = width if width is not None else length
        if dim is None:
            raise ValidationError(
                {"width": "Width is required for one dimension cost method."}
            )
        if dim < 0:
            raise ValidationError({"width": "Dimension must be >= 0."})
        other = length if length is not None else dim
        measure = other * dim / AREA_DIVISOR
        return quantize_money(unit_price * measure)

    if cost_method in (Service.CostMethod.TWO_DIMENSIONS, "perimeter"):
        if length is None or width is None:
            raise ValidationError(
                {
                    "length": (
                        "Length and width are required for two dimensions cost method."
                    ),
                    "width": (
                        "Length and width are required for two dimensions cost method."
                    ),
                }
            )
        if length < 0 or width < 0:
            raise ValidationError(
                {
                    "length": "Length and width must be >= 0.",
                    "width": "Length and width must be >= 0.",
                }
            )
        measure = Decimal("2") * (length + width) / CM_PER_METER
        return quantize_money(unit_price * measure)

    raise ValidationError({"cost_method": f"Unsupported cost method: {cost_method}"})


def apply_discount(*, amount: Decimal, discount: Decimal, field: str) -> Decimal:
    if discount < 0:
        raise ValidationError({field: "Discount must be >= 0."})
    if discount > amount:
        raise ValidationError({field: "Discount cannot exceed the amount."})
    return quantize_money(amount - discount)
