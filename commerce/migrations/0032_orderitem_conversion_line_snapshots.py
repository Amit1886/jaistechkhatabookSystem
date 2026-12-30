from decimal import Decimal

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("commerce", "0031_orderitem_source_description_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="orderitem",
            name="source_product_name",
            field=models.CharField(blank=True, default="", max_length=200),
        ),
        migrations.AlterField(
            model_name="orderitem",
            name="source_description",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="source_discount_amount",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=14,
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="source_tax_percent",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=6,
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="discount_amount",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                max_digits=14,
            ),
        ),
    ]
