"""
CRM Workflow Services
=====================
Provides the automation services that fire after a Lead is created or updated.

Flow:
    Lead saved → auto_assign_lead() → promote_lead_to_crm() →
    create_followup_for_lead() + notify_sales_team()

All functions are designed to be safe (never break the lead save flow).
"""

from __future__ import annotations

from django.utils import timezone


def create_followup_for_lead(lead, crm_customer) -> None:
    """
    Auto-creates a FollowUp for the CRM customer linked to a new lead.
    Scheduled 24 hours from now by default.
    Safe to call multiple times — checks for existing open follow-up first.
    """
    from crm.models import FollowUp

    if crm_customer is None:
        return

    # Avoid duplicate follow-ups for the same lead
    already_exists = FollowUp.objects.filter(
        customer=crm_customer,
        completed_at__isnull=True,
        title__startswith="Lead follow-up:",
    ).exists()
    if already_exists:
        return

    due = timezone.now() + timezone.timedelta(hours=24)
    FollowUp.objects.create(
        customer=crm_customer,
        owner=lead.assigned_to,
        title=f"Lead follow-up: {lead.name or lead.mobile or lead.email or 'Unknown'} ({lead.source})",
        due_at=due,
    )


def notify_sales_team(lead) -> None:
    """
    Sends an in-app Notification to the assigned sales agent (or all company agents
    if no specific agent is assigned yet).
    """
    from notifications.services import notify_user

    # Notify the specifically assigned agent
    if lead.assigned_to_id:
        try:
            source_label = lead.get_source_display() if hasattr(lead, 'get_source_display') else lead.source
            campaign_info = ""
            if lead.campaign_id:
                try:
                    campaign_info = f" via campaign '{lead.campaign.name}'"
                except Exception:
                    campaign_info = f" via campaign #{lead.campaign_id}"

            notify_user(
                user=lead.assigned_to,
                title=f"🎯 New Lead Assigned: {lead.name or lead.mobile or 'Unknown'}",
                body=(
                    f"A new {source_label} lead{campaign_info} has been assigned to you.\n"
                    f"Mobile: {lead.mobile or '—'} | Email: {lead.email or '—'}\n"
                    f"Status: {lead.status} | Score: {lead.score}"
                ),
                level="info",
                data={
                    "lead_id": lead.pk,
                    "lead_name": lead.name,
                    "lead_mobile": lead.mobile,
                    "lead_source": lead.source,
                    "campaign_id": lead.campaign_id,
                    "action_url": f"/crm/leads/{lead.pk}/",
                },
            )
        except Exception:
            pass  # Non-critical

    else:
        # No assigned agent — notify all agents in the company
        _notify_all_company_agents(lead)


def _notify_all_company_agents(lead) -> None:
    """Fallback: broadcast new unassigned lead to all agents in the company."""
    from django.contrib.auth import get_user_model
    from notifications.services import notify_user

    User = get_user_model()
    if lead.company is None:
        return

    agents = User.objects.filter(
        role__in=["agent", "super_agent", "manager"],
        userprofile__company=lead.company,
    ).distinct()[:20]  # Cap at 20 agents

    for agent in agents:
        try:
            notify_user(
                user=agent,
                title=f"📥 Unassigned Lead: {lead.name or lead.mobile or 'Unknown'}",
                body=f"New {lead.source} lead needs assignment. Mobile: {lead.mobile or '—'}",
                level="warning",
                data={
                    "lead_id": lead.pk,
                    "lead_source": lead.source,
                    "action_url": f"/crm/leads/",
                },
            )
        except Exception:
            pass


def track_deal_conversion(deal) -> None:
    """
    Called when a Deal is marked as won.
    Creates a LeadConversion record for full-funnel ROI tracking.
    Safe to call multiple times — uses get_or_create.
    """
    from crm.models import LeadConversion

    # Find the linked lead (via crm_customer → leads)
    lead = None
    campaign = None
    try:
        lead = deal.customer.leads.filter(
            crm_customer=deal.customer
        ).select_related("campaign").first()
        if lead:
            campaign = lead.campaign
    except Exception:
        pass

    # Build ROI snapshot
    roi_data = {
        "deal_value": float(deal.value or 0),
        "campaign_id": campaign.pk if campaign else None,
        "campaign_name": campaign.name if campaign else None,
        "campaign_spend": float(campaign.budget_spent or 0) if campaign else 0,
        "campaign_channel": campaign.channel if campaign else None,
        "lead_source": lead.source if lead else None,
        "lead_score": lead.score if lead else None,
        "won_at": timezone.now().isoformat(),
    }

    LeadConversion.objects.get_or_create(
        customer=deal.customer,
        deal=deal,
        defaults={
            "lead": lead,
            "campaign": campaign,
            "revenue": deal.value or 0,
            "roi_data": roi_data,
        },
    )

    # Update CustomerProfile lifecycle stage
    try:
        deal.customer.lifecycle_stage = "customer"
        deal.customer.save(update_fields=["lifecycle_stage"])
    except Exception:
        pass
