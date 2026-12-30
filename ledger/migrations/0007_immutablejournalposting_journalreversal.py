# Generated manually for the additive immutable-journal foundation.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0006_financialperiod"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ImmutableJournalPosting",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("source_type", models.CharField(db_index=True, max_length=100)),
                ("source_id", models.PositiveBigIntegerField(db_index=True)),
                ("fingerprint", models.CharField(max_length=64)),
                ("posted_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="immutable_journal_postings", to=settings.AUTH_USER_MODEL)),
                ("posted_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="immutable_journals_posted", to=settings.AUTH_USER_MODEL)),
                ("transaction", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="immutable_posting", to="ledger.ledgertransaction")),
            ],
        ),
        migrations.CreateModel(
            name="JournalReversal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reason", models.CharField(max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="journal_reversals_created", to=settings.AUTH_USER_MODEL)),
                ("original_transaction", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="reversal_request", to="ledger.ledgertransaction")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="journal_reversals", to=settings.AUTH_USER_MODEL)),
                ("reversal_transaction", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="reverses_transaction", to="ledger.ledgertransaction")),
            ],
        ),
        migrations.AddConstraint(
            model_name="immutablejournalposting",
            constraint=models.UniqueConstraint(fields=("owner", "source_type", "source_id"), name="uniq_immutable_journal_source"),
        ),
        migrations.AddIndex(
            model_name="immutablejournalposting",
            index=models.Index(fields=["owner", "source_type", "source_id"], name="idx_immutable_journal_src"),
        ),
        migrations.AddIndex(
            model_name="journalreversal",
            index=models.Index(fields=["owner", "created_at"], name="idx_journal_reversal_date"),
        ),
    ]
