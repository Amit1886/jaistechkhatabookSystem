"""
Enterprise Lead API Views — Phase 2 + 3
========================================
Endpoints:
  POST   /api/leads/leads/ingest/            — unified ingest gateway (any source)
  POST   /api/leads/leads/{id}/assign/        — assign lead to user
  POST   /api/leads/leads/{id}/convert/       — convert lead → CRM customer
  POST   /api/leads/leads/{id}/merge/         — manually merge duplicate into this lead
  GET    /api/leads/leads/{id}/duplicates/    — list potential duplicates
  POST   /api/leads/leads/{id}/move_stage/    — move lead_stage
  GET    /api/leads/leads/stats/              — pipeline stats summary
  GET    /api/leads/lead-activities/          — activities (read-only)
  POST   /api/leads/webhook/<source>/         — external webhook ingestion
"""

import logging

from django.contrib.auth import get_user_model
from django.db import models
from django.utils import timezone
from django.core.exceptions import PermissionDenied
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .duplicate_engine import find_duplicate, merge_duplicate
from .ingestion.gateway import LeadIngestionGateway
from .models import Lead, LeadActivity, LeadDuplicateRule
from .serializers import LeadActivitySerializer, LeadDuplicateRuleSerializer, LeadSerializer
from .services import assign_lead, auto_assign_lead, promote_lead_to_crm

User = get_user_model()
logger = logging.getLogger(__name__)

# ─── helpers ──────────────────────────────────────────────────────────────────

def _company(user):
    return getattr(getattr(user, "userprofile", None), "company", None)


def _crm_permission(user, key, resource=None):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        base_allowed = True
    else:
        try:
            base_allowed = bool(user.has_permission(key))
        except Exception:
            base_allowed = False
    if not base_allowed:
        return False
    try:
        from enterprise_control.abac_service import get_effective_abac_decision
        return get_effective_abac_decision("allow", user, key, resource=resource).final_decision == "allow"
    except Exception:
        return base_allowed


class LeadPermission(permissions.BasePermission):
    action_keys = {
        "list": "lead.view", "retrieve": "lead.view", "create": "lead.create",
        "update": "lead.edit", "partial_update": "lead.edit", "destroy": "lead.archive",
        "assign": "lead.assign", "merge": "lead.merge", "convert": "lead.convert",
        "move_stage": "lead.edit", "archive": "lead.archive", "restore": "lead.edit",
    }

    def has_permission(self, request, view):
        key = self.action_keys.get(getattr(view, "action", "list"), "lead.view")
        return _crm_permission(request.user, key)


class LeadActivityPermission(LeadPermission):
    action_keys = {
        "list": "activity.view", "retrieve": "activity.view",
        "create": "activity.create", "update": "activity.create",
        "partial_update": "activity.create", "destroy": "activity.create",
    }


# ─── LeadViewSet ──────────────────────────────────────────────────────────────

class LeadViewSet(viewsets.ModelViewSet):
    """
    Full CRUD + enterprise custom actions for Leads.
    """
    queryset = Lead.objects.select_related(
        "company", "assigned_to", "campaign", "crm_customer", "pincode"
    ).prefetch_related("activities").all()
    serializer_class = LeadSerializer
    permission_classes = [LeadPermission]

    # ── queryset scoping ───────────────────────────────────────────────────────

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs

        company = _company(user)
        qs = qs.filter(models.Q(company=company) | models.Q(company__isnull=True))
        include_archived = self.action == "restore" or self.request.query_params.get("include_archived") in {"1", "true", "yes"}
        if not include_archived:
            qs = qs.filter(is_archived=False)
        elif self.action != "restore" and not _crm_permission(user, "lead.view_archived"):
            qs = qs.filter(is_archived=False)

        role = (getattr(user, "role", "") or "").strip().lower()
        if role in {"agent", "super_agent"}:
            return qs.filter(assigned_to=user)
        if role == "customer":
            return qs.none()
        return qs

    # ── default create uses the gateway ───────────────────────────────────────

    def perform_create(self, serializer):
        user = self.request.user
        company = _company(user)
        data = dict(serializer.validated_data)
        data.setdefault("source", "manual")
        lead, _is_new = LeadIngestionGateway.ingest(
            source=data.get("source", "manual"),
            raw_payload=data,
            company=company,
            actor=user,
        )
        serializer.instance = lead

    # ── POST /leads/ingest/ ────────────────────────────────────────────────────

    @action(detail=False, methods=["post"], url_path="ingest")
    def ingest(self, request):
        """
        Unified lead ingestion endpoint.
        Accepts raw payload from any source; runs dedup + gateway logic.

        Request body:
          { source, name, mobile, email, ..., utm_source, ... }
        """
        company = _company(request.user)
        try:
            source = str(request.data.get("source") or "webhook")
            lead, is_new = LeadIngestionGateway.ingest(
                source=source,
                raw_payload=dict(request.data),
                company=company,
                actor=request.user,
            )
        except Exception as exc:
            logger.exception("Lead ingestion error: %s", exc)
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "action": "created" if is_new else "merged",
                "lead": LeadSerializer(lead, context={"request": request}).data,
                "duplicate_found": not is_new,
            },
            status=status.HTTP_201_CREATED if is_new else status.HTTP_200_OK,
        )

    # ── POST /leads/{id}/assign/ ───────────────────────────────────────────────

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        lead = self.get_object()
        assigned_to_id = request.data.get("assigned_to")
        if not assigned_to_id:
            return Response({"detail": "assigned_to is required"}, status=status.HTTP_400_BAD_REQUEST)
        assignee = User.objects.filter(id=assigned_to_id).first()
        if not assignee:
            return Response({"detail": "Assignee not found"}, status=status.HTTP_404_NOT_FOUND)
        assign_lead(lead, assigned_to=assignee, actor=request.user, reason=str(request.data.get("reason") or ""))
        return Response(LeadSerializer(lead, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        lead = self.get_object()
        lead.is_archived = True
        lead.archived_at = timezone.now()
        lead.archived_by = request.user
        lead.save(update_fields=["is_archived", "archived_at", "archived_by", "updated_at"])
        LeadActivity.objects.create(lead=lead, actor=request.user, activity_type="system", note="Lead archived")
        return Response(LeadSerializer(lead, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        lead = self.get_object()
        lead.is_archived = False
        lead.archived_at = None
        lead.archived_by = None
        lead.save(update_fields=["is_archived", "archived_at", "archived_by", "updated_at"])
        LeadActivity.objects.create(lead=lead, actor=request.user, activity_type="system", note="Lead restored")
        return Response(LeadSerializer(lead, context={"request": request}).data)

    # ── POST /leads/{id}/convert/ ──────────────────────────────────────────────

    @action(detail=True, methods=["post"])
    def convert(self, request, pk=None):
        """Convert a qualified lead into a CRM Customer."""
        lead = self.get_object()
        if lead.conversion_status == "converted":
            return Response({"detail": "Lead already converted."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            customer = promote_lead_to_crm(lead)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "detail": "Lead converted to CRM customer.",
                "crm_customer_id": customer.id if customer else None,
                "lead": LeadSerializer(lead, context={"request": request}).data,
            }
        )

    # ── GET /leads/{id}/duplicates/ ────────────────────────────────────────────

    @action(detail=True, methods=["get"])
    def duplicates(self, request, pk=None):
        """Return potential duplicate leads for this lead."""
        lead = self.get_object()
        company = lead.company
        rule = LeadDuplicateRule.objects.filter(company=company, is_active=True).first()

        candidates = []
        if rule:
            if rule.check_mobile and lead.mobile:
                candidates += list(
                    Lead.objects.filter(company=company, mobile=lead.mobile)
                    .exclude(pk=lead.pk)[:10]
                )
            if rule.check_email and lead.email:
                candidates += list(
                    Lead.objects.filter(company=company, email=lead.email)
                    .exclude(pk=lead.pk)[:10]
                )
            if rule.check_whatsapp and lead.whatsapp_number:
                candidates += list(
                    Lead.objects.filter(company=company, whatsapp_number=lead.whatsapp_number)
                    .exclude(pk=lead.pk)[:10]
                )
        # dedupe candidate list
        seen = set()
        unique = []
        for c in candidates:
            if c.pk not in seen:
                seen.add(c.pk)
                unique.append(c)

        return Response(LeadSerializer(unique, many=True, context={"request": request}).data)

    # ── POST /leads/{id}/merge/ ────────────────────────────────────────────────

    @action(detail=True, methods=["post"])
    def merge(self, request, pk=None):
        """
        Manually merge a duplicate lead into this (master) lead.
        Body: { "duplicate_id": <int> }
        """
        master = self.get_object()
        dup_id = request.data.get("duplicate_id")
        if not dup_id:
            return Response({"detail": "duplicate_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        duplicate = Lead.objects.filter(pk=dup_id, company=master.company).first()
        if not duplicate:
            return Response({"detail": "Duplicate lead not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            merge_duplicate(master=master, duplicate=duplicate, actor=request.user)
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "detail": f"Lead #{dup_id} merged into #{master.pk}.",
                "lead": LeadSerializer(master, context={"request": request}).data,
            }
        )

    # ── POST /leads/{id}/move_stage/ ──────────────────────────────────────────

    @action(detail=True, methods=["post"], url_path="move_stage")
    def move_stage(self, request, pk=None):
        """
        Move a lead to a different stage.
        Body: { "stage": "qualified" | "proposal" | ... }
        """
        lead = self.get_object()
        new_stage = request.data.get("stage", "").strip()
        valid_stages = [c[0] for c in Lead._meta.get_field("lead_stage").choices]
        if new_stage not in valid_stages:
            return Response(
                {"detail": f"Invalid stage. Choose from: {valid_stages}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        old_stage = lead.lead_stage
        lead.lead_stage = new_stage
        lead.save(update_fields=["lead_stage", "updated_at"])

        LeadActivity.objects.create(
            lead=lead,
            actor=request.user,
            activity_type="stage_change",
            note=f"Stage changed from {old_stage} → {new_stage}",
            payload={"from": old_stage, "to": new_stage},
        )
        return Response(LeadSerializer(lead, context={"request": request}).data)

    # ── GET /leads/stats/ ─────────────────────────────────────────────────────

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """
        Pipeline summary stats for the authenticated user's company.
        """
        qs = self.get_queryset()
        total = qs.count()
        by_status = dict(
            qs.values_list("status").annotate(n=models.Count("id")).order_by()
        )
        by_stage = dict(
            qs.values_list("lead_stage").annotate(n=models.Count("id")).order_by()
        )
        by_source = dict(
            qs.values_list("source").annotate(n=models.Count("id")).order_by()
        )
        converted = qs.filter(conversion_status="converted").count()
        return Response(
            {
                "total": total,
                "converted": converted,
                "conversion_rate": round(converted / total * 100, 1) if total else 0,
                "by_status": by_status,
                "by_stage": by_stage,
                "by_source": by_source,
            }
        )


# ─── LeadActivityViewSet ──────────────────────────────────────────────────────

class LeadActivityViewSet(viewsets.ModelViewSet):
    queryset = LeadActivity.objects.select_related("lead", "actor").all()
    serializer_class = LeadActivitySerializer
    permission_classes = [LeadActivityPermission]

    def perform_create(self, serializer):
        lead = serializer.validated_data["lead"]
        if lead.company != _company(self.request.user) and not self.request.user.is_superuser:
            raise PermissionDenied("Lead is outside the current company.")
        serializer.save(actor=self.request.user)

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        company = _company(user)
        return qs.filter(models.Q(lead__company=company) | models.Q(lead__company__isnull=True))


# ─── LeadDuplicateRuleViewSet ─────────────────────────────────────────────────

class LeadDuplicateRuleViewSet(viewsets.ModelViewSet):
    """Manage per-company duplicate detection rules."""
    queryset = LeadDuplicateRule.objects.all()
    serializer_class = LeadDuplicateRuleSerializer
    permission_classes = [LeadPermission]

    def get_queryset(self):
        if self.request.user.is_superuser:
            return super().get_queryset()
        company = _company(self.request.user)
        return super().get_queryset().filter(company=company)


# ─── WebhookIngestView ────────────────────────────────────────────────────────

class WebhookIngestView(APIView):
    """
    External webhook endpoint — receives raw payloads from ad platforms,
    forms, chatbots etc. and routes through the LeadIngestionGateway.

    URL:  POST /api/leads/webhook/<source>/
    Auth: Accepts token-auth OR allows anonymous (for public form submissions).
    """
    permission_classes = []  # public — gateway itself validates

    def post(self, request, source: str):
        payload = dict(request.data)
        payload["source"] = source.lower()

        # Try to resolve company from ?company_id= or header
        company_id = request.query_params.get("company_id") or request.headers.get("X-Company-Id")
        company = None
        if company_id:
            try:
                from core_settings.models import CompanySettings
                company = CompanySettings.objects.filter(pk=company_id).first()
            except Exception:
                pass

        try:
            lead, is_new = LeadIngestionGateway.ingest(
                source=source,
                raw_payload=payload,
                company=company,
            )
        except Exception as exc:
            logger.exception("Webhook ingest error [source=%s]: %s", source, exc)
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "action": "created" if is_new else "merged",
                "lead_id": lead.pk,
                "duplicate_found": not is_new,
            },
            status=status.HTTP_201_CREATED if is_new else status.HTTP_200_OK,
        )
