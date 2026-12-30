"""
CRM Workflow Signals
=====================
Django signals that fire when Deals change stage or are won/lost.
Handles lifecycle stage updates and conversion tracking.
"""

from __future__ import annotations

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

# Store pre-save state for change detection
_DEAL_PRE_SAVE_STATES: dict[int, dict] = {}


@receiver(pre_save, sender="crm.Deal")
def capture_deal_pre_save(sender, instance, **kwargs):
    """Capture old state before save so we can detect what changed."""
    if instance.pk:
        try:
            from crm.models import Deal
            old = Deal.objects.filter(pk=instance.pk).values(
                "stage_id", "is_won", "is_lost", "customer__lifecycle_stage"
            ).first()
            if old:
                _DEAL_PRE_SAVE_STATES[instance.pk] = old
        except Exception:
            pass


@receiver(post_save, sender="crm.Deal")
def on_deal_saved(sender, instance, created: bool, **kwargs):
    """
    On deal save:
    - If stage changed: log LeadActivity + update CustomerProfile lifecycle
    - If just won: create LeadConversion record
    - If just lost: update CustomerProfile lifecycle to 'lost'
    """
    try:
        old_state = _DEAL_PRE_SAVE_STATES.pop(instance.pk, {})

        # --- Stage change tracking ---
        old_stage_id = old_state.get("stage_id")
        if not created and old_stage_id and old_stage_id != instance.stage_id:
            _log_deal_stage_change(instance, old_stage_id)
            _update_lifecycle_stage(instance)

        # --- Deal won ---
        was_won = old_state.get("is_won", False)
        if instance.is_won and not was_won:
            _on_deal_won(instance)

        # --- Deal lost ---
        was_lost = old_state.get("is_lost", False)
        if instance.is_lost and not was_lost:
            _on_deal_lost(instance)

    except Exception:
        pass  # Never break deal save


def _log_deal_stage_change(deal, old_stage_id) -> None:
    """Log a LeadActivity when a deal moves between stages."""
    try:
        lead = _get_lead_for_deal(deal)
        if lead is None:
            return

        from leads.models import LeadActivity
        LeadActivity.objects.create(
            lead=lead,
            activity_type="stage_change",
            note=f"Deal '{deal.title}' moved to stage: {deal.stage.name}",
            payload={
                "deal_id": deal.pk,
                "from_stage_id": old_stage_id,
                "to_stage_id": deal.stage_id,
                "to_stage_name": deal.stage.name,
            },
        )
    except Exception:
        pass


def _update_lifecycle_stage(deal) -> None:
    """Sync CustomerProfile lifecycle_stage based on deal pipeline stage probability."""
    try:
        probability = deal.stage.probability if deal.stage else 0
        if probability >= 75:
            new_stage = "qualified"
        elif probability >= 40:
            new_stage = "opportunity"
        elif probability >= 10:
            new_stage = "prospect"
        else:
            new_stage = "lead"

        deal.customer.lifecycle_stage = new_stage
        deal.customer.save(update_fields=["lifecycle_stage"])
    except Exception:
        pass


def _on_deal_won(deal) -> None:
    """Handle deal won: create conversion record + update lifecycle + notify."""
    try:
        from crm_workflow.services import track_deal_conversion
        track_deal_conversion(deal=deal)
    except Exception:
        pass

    # Notify the deal customer about conversion
    try:
        from notifications.services import notify_user
        lead = _get_lead_for_deal(deal)
        if lead and lead.assigned_to:
            notify_user(
                user=lead.assigned_to,
                title=f"🏆 Deal Won! {deal.title}",
                body=f"Deal worth ₹{deal.value} has been marked as won. Conversion recorded.",
                level="success",
                data={
                    "deal_id": deal.pk,
                    "customer_id": deal.customer_id,
                    "revenue": float(deal.value or 0),
                    "action_url": f"/crm/customer/{deal.customer_id}/",
                },
            )
    except Exception:
        pass

    # Publish realtime event
    try:
        from realtime.services.publisher import publish_event
        publish_event("crm_live", "deal.won", {
            "deal_id": deal.pk,
            "title": deal.title,
            "value": float(deal.value or 0),
            "customer_id": deal.customer_id,
            "pipeline_id": deal.pipeline_id,
        })
    except Exception:
        pass


def _on_deal_lost(deal) -> None:
    """Handle deal lost: update lifecycle stage."""
    try:
        deal.customer.lifecycle_stage = "lost"
        deal.customer.save(update_fields=["lifecycle_stage"])
    except Exception:
        pass


def _get_lead_for_deal(deal):
    """Find the Lead associated with a Deal via metadata or crm_customer."""
    try:
        from leads.models import Lead
        meta = deal.metadata or {}
        lead_id = meta.get("lead_id")
        if lead_id:
            return Lead.objects.filter(pk=lead_id).select_related("assigned_to", "campaign").first()
        # Fallback: find via crm_customer
        return Lead.objects.filter(
            crm_customer=deal.customer
        ).select_related("assigned_to", "campaign").first()
    except Exception:
        return None
