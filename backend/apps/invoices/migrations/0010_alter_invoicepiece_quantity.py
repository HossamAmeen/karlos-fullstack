from decimal import ROUND_HALF_UP, Decimal

import django.core.validators
from django.db import migrations, models


def normalize_piece_counts(apps, schema_editor):
    """A piece count is a number of physical pieces, so make every row whole.

    Done before the column changes type so the rounding is ours and visible,
    not an implicit database cast. Stored money is deliberately left alone:
    a printed invoice must keep the totals that were printed, and an unprinted
    one is recalculated the next time it is edited.
    """
    InvoicePiece = apps.get_model("invoices", "InvoicePiece")
    for pk, quantity in InvoicePiece.objects.values_list("pk", "quantity").iterator():
        if quantity is None:
            whole = 1
        else:
            whole = int(
                Decimal(quantity).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            )
        whole = max(whole, 1)
        if quantity is None or Decimal(quantity) != whole:
            InvoicePiece.objects.filter(pk=pk).update(quantity=whole)


class Migration(migrations.Migration):

    dependencies = [
        ("invoices", "0009_payment_method"),
    ]

    operations = [
        migrations.RunPython(
            normalize_piece_counts,
            migrations.RunPython.noop,
            elidable=True,
        ),
        migrations.AlterField(
            model_name="invoicepiece",
            name="quantity",
            field=models.PositiveIntegerField(
                default=1, validators=[django.core.validators.MinValueValidator(1)]
            ),
        ),
    ]
