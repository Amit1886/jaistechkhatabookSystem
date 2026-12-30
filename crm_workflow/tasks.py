"""
CRM Workflow Celery Tasks
==========================
Background tasks that power the automated lead-to-crm workflow.

These tasks are intentionally lightweight wrappers around the services layer,
ensuring that any DB operations are non-blocking and retried on failure.
"""

from __future__ import annotations

from celery import shared_task


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def auto_create_followup_task(self, lead_id: int) -> str:
    """
    Background task: auto-create a CRM follow-up for a newly promoted lead.
    Retries up to 3 times with 60s delay on failure.
    """
    try:
        from leads.models import Lead
        from crm_workflow.services import create_followup_for_lead

        lead = Lead.objects.select_related("assigned_to", "crm_customer").filter(pk=lead_id).first()
        if lead is None:
            return f"Lead #{lead_id} not found — skipped"

        crm_customer = lead.crm_customer
        if crm_customer is None:
            return f"Lead #{lead_id} has no CRM customer yet — skipped"

        create_followup_for_lead(lead=lead, crm_customer=crm_customer)
        return f"Follow-up created for lead #{lead_id}"

    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def notify_lead_assigned_task(self, lead_id: int) -> str:
    """
    Background task: send in-app notification to the sales team when a lead is assigned.
    """
    try:
        from leads.models import Lead
        from crm_workflow.services import notify_sales_team

        lead = Lead.objects.select_related(
            "assigned_to", "campaign", "company"
        ).filter(pk=lead_id).first()

        if lead is None:
            return f"Lead #{lead_id} not found — skipped"

        notify_sales_team(lead=lead)
        return f"Notifications sent for lead #{lead_id}"

    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def promote_lead_to_crm_task(self, lead_id: int) -> str:
    """
    Background task: promote a lead into the CRM (create CustomerProfile + Deal).
    Can be triggered independently of signals for retry scenarios.
    """
    try:
        from leads.models import Lead
        from leads.services import promote_lead_to_crm

        lead = Lead.objects.select_related(
            "company", "campaign", "assigned_to"
        ).filter(pk=lead_id).first()

        if lead is None:
            return f"Lead #{lead_id} not found — skipped"

        from django.utils import timezone
        lead.crm_sync_attempts += 1
        lead.crm_sync_status = "processing"
        lead.crm_sync_last_error = ""
        lead.save(update_fields=["crm_sync_attempts", "crm_sync_status", "crm_sync_last_error", "updated_at"])
        crm_customer = promote_lead_to_crm(lead=lead)
        if crm_customer:
            lead.crm_sync_status = "completed"
            lead.crm_sync_at = timezone.now()
            lead.save(update_fields=["crm_sync_status", "crm_sync_at", "updated_at"])
            return f"Lead #{lead_id} promoted to CRM (CustomerProfile #{crm_customer.pk})"
        lead.crm_sync_status = "pending"
        lead.crm_sync_last_error = "No matching CRM user for mobile/email."
        lead.save(update_fields=["crm_sync_status", "crm_sync_last_error", "updated_at"])
        return f"Lead #{lead_id} could not be promoted (no matching user)"

    except Exception as exc:
        try:
            from leads.models import Lead
            Lead.objects.filter(pk=lead_id).update(crm_sync_status="failed", crm_sync_last_error=str(exc)[:2000])
        except Exception:
            pass
        raise self.retry(exc=exc)


@shared_task
def process_overdue_followups() -> int:
    """
    Periodic task: Notify agents about overdue CRM follow-ups.
    Should be scheduled via Celery beat (e.g., every 4 hours).
    """
    from django.utils import timezone
    from crm.models import FollowUp
    from notifications.services import notify_user

    overdue = FollowUp.objects.select_related(
        "customer__user", "owner"
    ).filter(
        completed_at__isnull=True,
        due_at__lt=timezone.now(),
        owner__isnull=False,
    ).order_by("due_at")[:100]

    notified = 0
    for fu in overdue:
        try:
            notify_user(
                user=fu.owner,
                title=f"⏰ Overdue Follow-up: {fu.title}",
                body=f"Follow-up for {fu.customer.user.get_full_name() or fu.customer.user.username} is overdue since {fu.due_at.strftime('%d %b %Y %H:%M')}.",
                level="warning",
                data={
                    "followup_id": fu.pk,
                    "customer_id": fu.customer_id,
                    "action_url": f"/crm/customer/{fu.customer_id}/",
                },
            )
            notified += 1
        except Exception:
            pass

    return notified
