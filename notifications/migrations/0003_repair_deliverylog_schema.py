from django.db import migrations


def repair_delivery_log(apps, schema_editor):
    connection = schema_editor.connection
    table_names = connection.introspection.table_names()
    if "notifications_deliverylog" in table_names:
        return
    DeliveryLog = apps.get_model("notifications", "DeliveryLog")
    schema_editor.create_model(DeliveryLog)


class Migration(migrations.Migration):
    dependencies = [("notifications", "0002_rename_notificatio_notific_593949_idx_notificatio_notific_5e3e1d_idx_and_more")]
    operations = [migrations.RunPython(repair_delivery_log, migrations.RunPython.noop)]