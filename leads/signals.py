from __future__ import annotations

from django.db.models.signals import post_save
from django.dispatch import receiver

from leads.models import Lead
from realtime.services.publisher import publish_event


@receiver(post_save, sender=Lead)
def publish_lead_events(sender, instance: Lead, created: bool, **kwargs):
    payload = {
        "id": instance.id,
        "name": instance.name,
        "mobile": instance.mobile,
        "email": instance.email,
        "status": instance.status,
        "score": instance.score,
        "assigned_to": instance.assigned_to_id,
        "source": instance.source,
        "campaign_id": instance.campaign_id,
        "crm_customer_id": instance.crm_customer_id,
        "created_at": instance.created_at.isoformat(),
    }
    event_type = "lead.created" if created else "lead.updated"
    publish_event("leads_live", event_type, payload)

    # --- Voice call on new lead (existing behaviour, preserved) ---
    try:
        from voice.services import start_voice_call
        from voice.models import VoiceCall
        if created:
            start_voice_call(instance, trigger=VoiceCall.Trigger.NEW_LEAD)
    except Exception:
        pass

    # --- Enterprise: promote lead to CRM + notify sales team ---
    if created:
        _on_lead_created(instance)
    else:
        _on_lead_updated(instance)


def _on_lead_created(lead: Lead) -> None:
    """
    Called synchronously after a new lead is saved.
    Triggers CRM promotion and sales notifications via background tasks.
    """
    try:
        from django.utils import timezone
        from leads.services import promote_lead_to_crm

        Lead.objects.filter(pk=lead.pk).update(
            crm_sync_status="processing",
            crm_sync_attempts=lead.crm_sync_attempts + 1,
            crm_sync_last_error="",
        )
        crm_customer = promote_lead_to_crm(lead=lead)
        if crm_customer:
            Lead.objects.filter(pk=lead.pk).update(
                crm_sync_status="completed",
                crm_sync_at=timezone.now(),
                crm_sync_last_error="",
            )
            from crm_workflow.services import create_followup_for_lead
            create_followup_for_lead(lead=lead, crm_customer=crm_customer)
        else:
            Lead.objects.filter(pk=lead.pk).update(
                crm_sync_status="pending",
                crm_sync_last_error="No matching CRM user for mobile/email.",
            )
    except Exception as exc:
        Lead.objects.filter(pk=lead.pk).update(
            crm_sync_status="failed",
            crm_sync_last_error=str(exc)[:2000],
        )

    try:
        from crm_workflow.tasks import promote_lead_to_crm_task, notify_lead_assigned_task

        # Promote to CRM (creates CustomerProfile + Deal) asynchronously
        try:
            promote_lead_to_crm_task.delay(lead.pk)
        except Exception:
            # If Celery is not running, do it synchronously
            try:
                from leads.services import promote_lead_to_crm
                crm_customer = promote_lead_to_crm(lead=lead)
                # Create follow-up synchronously
                if crm_customer:
                    from crm_workflow.services import create_followup_for_lead
                    create_followup_for_lead(lead=lead, crm_customer=crm_customer)
            except Exception:
                pass

        # Notify sales team asynchronously
        try:
            notify_lead_assigned_task.delay(lead.pk)
        except Exception:
            # Synchronous fallback
            try:
                from crm_workflow.services import notify_sales_team
                notify_sales_team(lead=lead)
            except Exception:
                pass

    except Exception:
        pass  # Never break lead creation


def _on_lead_updated(lead: Lead) -> None:
    """
    Called after a lead update — handles assignment changes.
    """
    try:
        # If just got assigned (or reassigned), notify new agent
        if lead.assigned_to_id and lead.crm_customer_id is None:
            # Try late CRM promotion
            try:
                from crm_workflow.tasks import promote_lead_to_crm_task
                promote_lead_to_crm_task.delay(lead.pk)
            except Exception:
                pass

        # If lead status changed to 'won', create conversion record
        if lead.status == Lead.Status.WON and lead.crm_customer_id:
            try:
                from crm.models import Deal
                deal = Deal.objects.filter(
                    customer_id=lead.crm_customer_id,
                    metadata__lead_id=lead.pk,
                ).first()
                if deal and not deal.is_won:
                    deal.is_won = True
                    deal.save(update_fields=["is_won", "updated_at"])
            except Exception:
                pass

    except Exception:
        pass

