from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import get_user_model
from django.views import View

from django.contrib import messages
from crm.forms import CustomerCreateForm, CustomerUpdateForm
from crm.models import CallLog, CustomerNote, CustomerProfile, FollowUp, Pipeline, PipelineStage, Deal
from crm.serializers import CallLogSerializer, CustomerNoteSerializer, CustomerProfileSerializer, FollowUpSerializer, DealSerializer, PipelineSerializer, PipelineStageSerializer

try:
    from khataapp.models import Party, CreditAccount, CreditEntry
    _HAS_KHATA = True
except ImportError:
    _HAS_KHATA = False

try:
    from leads.models import Lead, LeadActivity
    _HAS_LEADS = True
except ImportError:
    _HAS_LEADS = False

try:
    from marketing.models import Campaign, CampaignMessage
    _HAS_CAMPAIGNS = True
except ImportError:
    _HAS_CAMPAIGNS = False

try:
    from billing.models import Subscription, SubscriptionHistory, Plan
    _HAS_BILLING = True
except ImportError:
    _HAS_BILLING = False

try:
    from commerce.models import Order as CommerceOrder, Payment as CommercePayment
    _HAS_COMMERCE = True
except ImportError:
    _HAS_COMMERCE = False

try:
    from commerce.models import Order, Invoice, Payment
    _HAS_COMMERCE_ORDER = True
except ImportError:
    _HAS_COMMERCE_ORDER = False

try:
    from ledger.models import LedgerTransaction, LedgerEntry, Receipt
    _HAS_LEDGER = True
except ImportError:
    _HAS_LEDGER = False

try:
    from allauth.socialaccount.models import SocialAccount
    _HAS_SOCIAL = True
except ImportError:
    _HAS_SOCIAL = False

try:
    from whatsapp.models import Customer as WhatsappCustomer, WhatsAppMessage
    _HAS_WHATSAPP = True
except ImportError:
    _HAS_WHATSAPP = False

try:
    from analytics.models import CreditRiskScore
    _HAS_CREDIT_RISK = True
except ImportError:
    _HAS_CREDIT_RISK = False


class _CompanyScopedMixin:
    def _get_user_company(self):
        try:
            profile = getattr(self.request.user, "userprofile", None)
            if profile is not None:
                return profile.company if hasattr(profile, "company") else None
        except Exception:
            pass
        return None

    def _company(self):
        return self._get_user_company()

    def scope_queryset(self, qs):
        user = self.request.user
        if user.is_superuser:
            return qs
        company = self._company()
        if company is None:
            return qs.none()
        return qs.filter(company=company) if qs.model is CustomerProfile else qs.filter(customer__company=company)

    def require_company(self):
        company = self._company()
        if company is None:
            raise PermissionDenied("Select a company before using CRM.")
        return company

    def require_customer_scope(self, customer):
        if self.request.user.is_superuser:
            return
        company = self.require_company()
        if customer.company_id != company.pk:
            raise PermissionDenied("This customer belongs to another company.")


class CustomerProfileViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = CustomerProfile.objects.order_by("-id")
    serializer_class = CustomerProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        if self.request.user.is_superuser:
            serializer.save()
        else:
            serializer.save(company=self.require_company())


class CRMDashboardView(LoginRequiredMixin, View):

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _get_company(self, request):
        from django.db import connection
        try:
            profile = getattr(request.user, "userprofile", None)
            if profile is not None:
                return profile.company if hasattr(profile, "company") else None
        except Exception:
            pass
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT company_id FROM accounts_userprofile WHERE user_id = %s",
                    [request.user.pk]
                )
                row = cursor.fetchone()
                if row and row[0]:
                    from core_settings.models import CompanySettings
                    return CompanySettings.objects.filter(pk=row[0]).first()
        except Exception:
            pass
        return None

    def _lead_funnel_ctx(self, company):
        """Lead funnel stage counts for dashboard panel."""
        try:
            from leads.models import Lead
            from django.db.models import Count
            qs = Lead.objects.filter(company=company)
            counts = qs.values("status").annotate(c=Count("id"))
            status_map = {r["status"]: r["c"] for r in counts}
            total = sum(status_map.values()) or 1
            funnel = [
                {"label": "New",       "status": "new",       "count": status_map.get("new", 0),       "color": "#3b82f6"},
                {"label": "Hot",       "status": "hot",       "count": status_map.get("hot", 0),       "color": "#ef4444"},
                {"label": "Warm",      "status": "warm",      "count": status_map.get("warm", 0),      "color": "#f59e0b"},
                {"label": "Qualified", "status": "qualified", "count": status_map.get("qualified", 0), "color": "#8b5cf6"},
                {"label": "Won",       "status": "won",       "count": status_map.get("won", 0),       "color": "#10b981"},
                {"label": "Lost",      "status": "lost",      "count": status_map.get("lost", 0),      "color": "#6b7280"},
            ]
            for f in funnel:
                f["pct"] = round(f["count"] / total * 100)
            won = status_map.get("won", 0)
            lost = status_map.get("lost", 0)
            conversion_rate = round(won / (won + lost) * 100, 1) if (won + lost) > 0 else 0
            return {
                "lead_funnel": funnel,
                "lead_total": sum(status_map.values()),
                "lead_conversion_rate": conversion_rate,
            }
        except Exception:
            return {"lead_funnel": [], "lead_total": 0, "lead_conversion_rate": 0}

    def _campaign_roi_ctx(self, company):
        """Campaign ROI stats from LeadConversion records."""
        try:
            from marketing.models import Campaign
            from crm.models import LeadConversion
            from django.db.models import Sum, Count
            campaigns = Campaign.objects.filter(company=company).order_by("-created_at")[:8]
            roi_rows = []
            for c in campaigns:
                conversions = LeadConversion.objects.filter(campaign=c)
                revenue = conversions.aggregate(r=Sum("revenue"))["r"] or 0
                conv_count = conversions.count()
                spend = float(getattr(c, "budget_spent", None) or 0)
                leads_count = c.leads.count() if hasattr(c, "leads") else 0
                roi = round((float(revenue) - spend) / spend * 100, 1) if spend > 0 else None
                roi_rows.append({
                    "campaign": c,
                    "leads_count": leads_count,
                    "conv_count": conv_count,
                    "revenue": revenue,
                    "spend": spend,
                    "roi": roi,
                })
            total_revenue = sum(r["revenue"] for r in roi_rows)
            total_spend = sum(r["spend"] for r in roi_rows)
            return {
                "campaign_roi_rows": roi_rows,
                "total_campaign_revenue": total_revenue,
                "total_campaign_spend": total_spend,
            }
        except Exception:
            return {"campaign_roi_rows": [], "total_campaign_revenue": 0, "total_campaign_spend": 0}

    def _sales_activity_ctx(self, company):
        """Follow-ups overdue + due today for Sales Activity panel."""
        try:
            from django.utils import timezone
            from django.db.models import Count
            now = timezone.now()
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            today_end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
            overdue_fups = FollowUp.objects.select_related(
                "customer__user", "owner"
            ).filter(
                customer__company=company,
                completed_at__isnull=True,
                due_at__lt=today_start,
            ).order_by("due_at")[:10]
            today_fups = FollowUp.objects.select_related(
                "customer__user", "owner"
            ).filter(
                customer__company=company,
                completed_at__isnull=True,
                due_at__gte=today_start,
                due_at__lte=today_end,
            ).order_by("due_at")[:10]
            return {
                "overdue_followups": overdue_fups,
                "today_followups": today_fups,
                "overdue_count": FollowUp.objects.filter(
                    customer__company=company,
                    completed_at__isnull=True,
                    due_at__lt=today_start,
                ).count(),
                "today_count": FollowUp.objects.filter(
                    customer__company=company,
                    completed_at__isnull=True,
                    due_at__gte=today_start,
                    due_at__lte=today_end,
                ).count(),
            }
        except Exception:
            return {"overdue_followups": [], "today_followups": [], "overdue_count": 0, "today_count": 0}

    # ------------------------------------------------------------------
    # GET
    # ------------------------------------------------------------------
    def get(self, request):
        company = self._get_company(request)
        customers = CustomerProfile.objects.select_related("user").filter(company=company).order_by("-id")[:8]
        scoped = CustomerProfile.objects.filter(company=company)
        deals = Deal.objects.select_related("customer", "pipeline", "stage").filter(
            customer__company=company
        ).order_by("-created_at")[:10]
        pipelines = Pipeline.objects.filter(company=company, is_active=True).order_by("name")[:5]
        return render(request, "crm/dashboard.html", {
            "customers": customers,
            "customer_count": scoped.count(),
            "note_count": CustomerNote.objects.filter(customer__company=company).count(),
            "call_count": CallLog.objects.filter(customer__company=company).count(),
            "followup_count": FollowUp.objects.filter(customer__company=company, completed_at__isnull=True).count(),
            "deals": deals,
            "deal_count": Deal.objects.filter(customer__company=company).count(),
            "pipelines": pipelines,
            "pipeline_count": pipelines.count(),
            **self._lead_funnel_ctx(company),
            **self._campaign_roi_ctx(company),
            **self._sales_activity_ctx(company),
        })


class CustomerDetailView(LoginRequiredMixin, View):
    def _get_company(self, request):
        try:
            profile = getattr(request.user, "userprofile", None)
            if profile is not None:
                return profile.company if hasattr(profile, "company") else None
        except Exception:
            pass
        return None

    def get(self, request, pk):
        company = self._get_company(request)
        customer = get_object_or_404(
            CustomerProfile.objects.select_related("user"),
            pk=pk,
        )

        if not request.user.is_superuser and customer.company_id != getattr(company, "pk", None):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied("This customer does not belong to your company.")

        notes = CustomerNote.objects.select_related("author").filter(customer=customer).order_by("-created_at")[:30]
        calls = CallLog.objects.select_related("agent").filter(customer=customer).order_by("-created_at")[:30]
        followups = FollowUp.objects.select_related("owner").filter(customer=customer).order_by("-due_at")[:30]

        notes_count = CustomerNote.objects.filter(customer=customer).count()
        calls_count = CallLog.objects.filter(customer=customer).count()
        followups_open_count = FollowUp.objects.filter(customer=customer, completed_at__isnull=True).count()

        user_obj = customer.user
        user_id = user_obj.pk

        party = None
        if _HAS_KHATA:
            party = Party.objects.select_related("pincode").filter(owner=user_id).first()

        social_accounts = []
        if _HAS_SOCIAL:
            social_accounts = SocialAccount.objects.filter(user_id=user_id)

        whatsapp_customers = []
        whatsapp_messages = []
        if _HAS_WHATSAPP:
            whatsapp_customers = WhatsappCustomer.objects.select_related("whatsapp_account").filter(owner=user_id)[:10]
            whatsapp_messages = WhatsAppMessage.objects.select_related("whatsapp_account").filter(owner=user_id).order_by("-created_at")[:30]

        orders = []
        if _HAS_COMMERCE_ORDER:
            orders = Order.objects.select_related("party").filter(placed_by=user_id).order_by("-created_at")[:10]

        payments = []
        if _HAS_COMMERCE_ORDER:
            payments = Payment.objects.filter(invoice__order__placed_by=user_id).order_by("-created_at")[:10]

        credit_account = None
        credit_entries = []
        if _HAS_KHATA:
            credit_account = CreditAccount.objects.filter(user_id=user_id).first()
            if credit_account:
                credit_entries = CreditEntry.objects.filter(account=credit_account).order_by("-created_at")[:10]

        credit_risk = None
        if _HAS_CREDIT_RISK:
            try:
                credit_risk = CreditRiskScore.objects.filter(user_id=user_id).latest("generated_at")
            except Exception:
                credit_risk = None

        ledger_txns = []
        if _HAS_LEDGER:
            ledger_txns = LedgerTransaction.objects.filter(owner=user_id).order_by("-date")[:10]

        receipts = []
        if _HAS_LEDGER:
            receipts = Receipt.objects.filter(owner=user_id).order_by("-created_at")[:10]

        stock_entries = []
        if _HAS_LEDGER:
            stock_entries = LedgerEntry.objects.filter(party=party).order_by("-created_at")[:10] if party else []

        lead = None
        lead_activities = []
        if _HAS_LEADS and (customer.user.mobile or customer.user.email):
            lead_query = Q()
            if customer.user.mobile:
                lead_query |= Q(mobile=customer.user.mobile)
            if customer.user.email:
                lead_query |= Q(email=customer.user.email)
            lead_query |= Q(metadata__customer_profile_id=customer.pk)
            lead = Lead.objects.select_related("assigned_to", "created_by", "company").filter(
                company=company
            ).filter(lead_query).first()
        if lead and _HAS_LEADS:
            lead_activities = LeadActivity.objects.select_related("actor").filter(lead=lead).order_by("-created_at")[:20]

        campaign_messages = []
        if _HAS_CAMPAIGNS and customer.user.mobile:
            cmp_query = Q()
            cmp_query |= Q(lead__mobile=customer.user.mobile)
            if customer.user.email:
                cmp_query |= Q(lead__email=customer.user.email)
            campaign_messages = CampaignMessage.objects.select_related("campaign").filter(cmp_query).order_by("-sent_at")[:15]

        subscription = None
        subscription_history = []
        if _HAS_BILLING:
            subscription = Subscription.objects.select_related("plan").filter(user_id=user_id, status="active").first()
            subscription_history = SubscriptionHistory.objects.select_related("plan").filter(user_id=user_id).order_by("-created_at")[:15]

        deals = Deal.objects.select_related("pipeline", "stage").filter(customer=customer).order_by("-created_at")[:15]
        pipelines = Pipeline.objects.filter(company=company, is_active=True).order_by("name")

        return render(request, "crm/customer_detail.html", {
            "customer": customer,
            "notes": notes,
            "calls": calls,
            "followups": followups,
            "company": company,
            "notes_count": notes_count,
            "calls_count": calls_count,
            "followups_open_count": followups_open_count,
            "party": party,
            "social_accounts": social_accounts,
            "whatsapp_customers": whatsapp_customers,
            "whatsapp_messages": whatsapp_messages,
            "orders": orders,
            "payments": payments,
            "credit_account": credit_account,
            "credit_entries": credit_entries,
            "credit_risk": credit_risk,
            "ledger_txns": ledger_txns,
            "receipts": receipts,
            "stock_entries": stock_entries,
            "lead": lead,
            "lead_activities": lead_activities,
            "campaign_messages": campaign_messages,
            "subscription": subscription,
            "subscription_history": subscription_history,
            "deals": deals,
            "pipelines": pipelines,
        })


class CustomersListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = CustomerProfile.objects.select_related("user", "company")
        qs = _company_filter(request, qs)

        q = (request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(user__username__icontains=q) | Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q))

        stage = (request.GET.get("stage") or "").strip()
        if stage:
            qs = qs.filter(lifecycle_stage=stage)

        customers = qs.order_by("-id")[:200]
        return render(request, "crm/customers_list.html", {
            "customers": customers,
            "q": q,
            "stage": stage,
        })


class DealListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = Deal.objects.select_related("customer", "pipeline", "stage")
        qs = _company_filter(request, qs, customer_field="customer__company")

        q = (request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(title__icontains=q)

        pipeline_id = request.GET.get("pipeline", "")
        if pipeline_id:
            qs = qs.filter(pipeline_id=pipeline_id)

        stage_id = request.GET.get("stage", "")
        if stage_id:
            qs = qs.filter(stage_id=stage_id)

        won = request.GET.get("won", "")
        if won == "1":
            qs = qs.filter(is_won=True)
        elif won == "0":
            qs = qs.filter(is_won=False, is_lost=False)

        deals = qs.order_by("-created_at")[:200]
        pipelines = Pipeline.objects.filter(company=_get_company_for_filter(request), is_active=True).order_by("name")
        return render(request, "crm/deals_list.html", {
            "deals": deals,
            "pipelines": pipelines,
            "q": q,
            "pipeline_id": pipeline_id,
            "stage_id": stage_id,
            "won": won,
        })


class DealKanbanView(LoginRequiredMixin, View):
    def get(self, request):
        company = _get_company_for_filter(request)
        pipelines = Pipeline.objects.filter(company=company, is_active=True).order_by("name")
        stages = PipelineStage.objects.filter(pipeline__company=company, is_active=True).order_by("sort_order")
        deals = Deal.objects.select_related("customer", "pipeline", "stage").filter(
            customer__company=company
        ).order_by("-created_at")[:200]

        deals_by_stage = {}
        for stage in stages:
            deals_by_stage[stage.pk] = [d for d in deals if d.stage_id == stage.pk]

        return render(request, "crm/kanban.html", {
            "pipelines": pipelines,
            "stages": stages,
            "deals": deals,
            "deals_by_stage": deals_by_stage,
            "pipeline_id": request.GET.get("pipeline", ""),
        })


class PipelineListView(LoginRequiredMixin, View):
    def get(self, request):
        pipelines = Pipeline.objects.filter(company=_get_company_for_filter(request), is_active=True).order_by("name")
        for p in pipelines:
            p.stage_count = PipelineStage.objects.filter(pipeline=p).count()
            p.deal_count = Deal.objects.filter(pipeline=p).count()
        return render(request, "crm/pipeline_list.html", {"pipelines": pipelines})


class PipelineDetailView(LoginRequiredMixin, View):
    def get(self, request, pk):
        company = _get_company_for_filter(request)
        pipeline = get_object_or_404(Pipeline, pk=pk)
        if not request.user.is_superuser and pipeline.company_id != getattr(company, "pk", None):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied("This pipeline does not belong to your company.")
        stages = PipelineStage.objects.filter(pipeline=pipeline, is_active=True).order_by("sort_order")
        deals = Deal.objects.select_related("customer", "stage").filter(pipeline=pipeline).order_by("-created_at")[:200]

        customer_id = request.GET.get("customer", "")
        if customer_id:
            deals = deals.filter(customer_id=customer_id)

        deals_by_stage = {}
        for stage in stages:
            deals_by_stage[stage.pk] = [d for d in deals if d.stage_id == stage.pk]

        return render(request, "crm/pipeline_detail.html", {
            "pipeline": pipeline,
            "stages": stages,
            "deals": deals,
            "deals_by_stage": deals_by_stage,
        })


class NotesListView(LoginRequiredMixin, View):
    def get(self, request):
        notes = _company_filter(request, CustomerNote.objects.select_related("customer", "author")).order_by("-created_at")[:200]
        customers = _company_filter(request, CustomerProfile.objects.select_related("user")).order_by("-id")[:200]
        return render(request, "crm/notes_list.html", {"notes": notes, "customers": customers})


class CallsListView(LoginRequiredMixin, View):
    def get(self, request):
        calls = _company_filter(request, CallLog.objects.select_related("customer", "agent")).order_by("-created_at")[:200]
        customers = _company_filter(request, CustomerProfile.objects.select_related("user")).order_by("-id")[:200]
        return render(request, "crm/calls_list.html", {"calls": calls, "customers": customers})


class FollowUpsListView(LoginRequiredMixin, View):
    def get(self, request):
        followups = _company_filter(request, FollowUp.objects.select_related("customer", "owner")).order_by("-due_at")[:200]
        customers = _company_filter(request, CustomerProfile.objects.select_related("user")).order_by("-id")[:200]
        return render(request, "crm/followups_list.html", {"followups": followups, "customers": customers})


class CustomerNoteViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = CustomerNote.objects.select_related("customer", "author").order_by("-id")
    serializer_class = CustomerNoteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self.require_customer_scope(serializer.validated_data["customer"])
        serializer.save(author=self.request.user)


class CallLogViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = CallLog.objects.select_related("customer", "agent").order_by("-id")
    serializer_class = CallLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self.require_customer_scope(serializer.validated_data["customer"])
        serializer.save(agent=self.request.user)


class FollowUpViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = FollowUp.objects.select_related("customer", "owner").order_by("-id")
    serializer_class = FollowUpSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self.require_customer_scope(serializer.validated_data["customer"])
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        obj = self.get_object()
        obj.mark_done()
        return Response(FollowUpSerializer(obj, context={"request": request}).data)


class PipelineViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = Pipeline.objects.order_by("name")
    serializer_class = PipelineSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        serializer.save(company=self.require_company())


class PipelineStageViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = PipelineStage.objects.order_by("sort_order")
    serializer_class = PipelineStageSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        pipeline_id = self.request.query_params.get("pipeline", None)
        if pipeline_id:
            qs = qs.filter(pipeline_id=pipeline_id)
        return qs

    def perform_create(self, serializer):
        serializer.save()


class DealViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    queryset = Deal.objects.select_related("customer", "pipeline", "stage").order_by("-created_at")
    serializer_class = DealSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self.require_customer_scope(serializer.validated_data["customer"])
        serializer.save()


def _get_company_for_filter(request):
    try:
        profile = getattr(request.user, "userprofile", None)
        if profile is not None:
            return profile.company if hasattr(profile, "company") else None
    except Exception:
        pass
    return None


def _company_filter(request, qs, customer_field="customer__company"):
    user = request.user
    if user.is_superuser:
        return qs
    company = getattr(getattr(user, "userprofile", None), "company", None)
    if company is None:
        return qs.none()
    return qs.filter(**{customer_field: company})

class LeadsUnifiedView(LoginRequiredMixin, View):
    """Company-scoped CRM lead inbox with server-side filters and CSV export."""

    def get(self, request):
        from django.core.paginator import Paginator
        from django.http import HttpResponse
        from leads.models import Lead

        company = _get_company_for_filter(request)
        leads = Lead.objects.select_related("assigned_to", "campaign", "crm_customer").filter(company=company)
        filters = {key: (request.GET.get(key) or "").strip() for key in ("status", "source", "assigned_to", "campaign", "pincode", "q")}
        if filters["status"]: leads = leads.filter(status=filters["status"])
        if filters["source"]: leads = leads.filter(source=filters["source"])
        if filters["assigned_to"]: leads = leads.filter(assigned_to_id=filters["assigned_to"])
        if filters["campaign"]: leads = leads.filter(campaign_id=filters["campaign"])
        if filters["pincode"]: leads = leads.filter(Q(pincode_text__icontains=filters["pincode"]) | Q(pincode__code__icontains=filters["pincode"]))
        if filters["q"]: leads = leads.filter(Q(name__icontains=filters["q"]) | Q(mobile__icontains=filters["q"]) | Q(email__icontains=filters["q"]))
        leads = leads.order_by("-created_at")
        if request.GET.get("format") == "csv":
            import csv
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="crm-leads.csv"'
            writer = csv.writer(response); writer.writerow(["ID", "Name", "Mobile", "Email", "Source", "Campaign", "Status", "Score", "Assigned", "Created"])
            for lead in leads[:10000]: writer.writerow([lead.pk, lead.name, lead.mobile, lead.email, lead.source, getattr(lead.campaign, "name", ""), lead.status, lead.score, getattr(lead.assigned_to, "username", ""), lead.created_at.isoformat()])
            return response
        page = Paginator(leads, 50).get_page(request.GET.get("page"))
        from marketing.models import Campaign
        from django.contrib.auth import get_user_model
        return render(request, "crm/leads_unified.html", {"page_obj": page, "leads": page.object_list, "filters": filters, "campaigns": Campaign.objects.filter(company=company).order_by("name"), "agents": get_user_model().objects.filter(userprofile__company=company).order_by("username")})
class CRM360View(LoginRequiredMixin, View):
    """Single customer workspace: journey, commercial history, and actions."""
    template_name = "crm/customer_360.html"

    def _customer(self, request, pk):
        customer = get_object_or_404(CustomerProfile.objects.select_related("user", "company"), pk=pk)
        if not request.user.is_superuser and customer.company_id != getattr(_get_company_for_filter(request), "pk", None):
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied("This customer belongs to another company.")
        return customer

    def get(self, request, pk):
        customer = self._customer(request, pk)
        from crm.models import CRMInteraction
        lead = customer.leads.select_related("campaign", "assigned_to").order_by("-created_at").first()
        party = None; orders = []; invoices = []; payments = []; quotations = []; ledger_entries = []
        try:
            from khataapp.models import Party, Transaction
            party = Party.objects.filter(Q(mobile=customer.user.mobile) | Q(email__iexact=customer.user.email)).first()
            if party:
                ledger_entries = Transaction.objects.filter(party=party).order_by("-date", "-id")[:20]
        except Exception:
            pass
        try:
            from commerce.models import Order, Invoice, Payment, Quotation
            if party:
                orders = Order.objects.filter(party=party).order_by("-created_at")[:15]
                invoices = Invoice.objects.filter(order__party=party).order_by("-created_at")[:15]
                payments = Payment.objects.filter(invoice__order__party=party).order_by("-created_at")[:15]
                quotations = Quotation.objects.filter(party=party).order_by("-created_at")[:15]
        except Exception:
            pass
        timeline = list(CRMInteraction.objects.filter(customer=customer).select_related("owner", "lead").order_by("-created_at")[:30])
        return render(request, self.template_name, {"customer": customer, "lead": lead, "party": party, "deals": customer.deals.select_related("pipeline", "stage").order_by("-created_at")[:15], "followups": customer.followups.filter(completed_at__isnull=True).order_by("due_at")[:15], "interactions": timeline, "activities": lead.activities.select_related("actor").order_by("-created_at")[:20] if lead else [], "orders": orders, "invoices": invoices, "payments": payments, "quotations": quotations, "ledger_entries": ledger_entries})

    def post(self, request, pk):
        from crm.models import CRMInteraction
        from django.utils import timezone
        from django.core.mail import send_mail
        from uuid import uuid4
        customer = self._customer(request, pk)
        channel = request.POST.get("channel", CRMInteraction.Channel.NOTE)
        if channel not in dict(CRMInteraction.Channel.choices): channel = CRMInteraction.Channel.NOTE
        subject = (request.POST.get("subject") or "").strip()[:200]
        body = (request.POST.get("body") or "").strip()
        scheduled_at = request.POST.get("scheduled_at") or None
        meta = {}
        if channel == CRMInteraction.Channel.VIDEO:
            meta["meeting_url"] = f"https://meet.jit.si/billentra-crm-{customer.pk}-{uuid4().hex[:10]}"
            body = (body + "\n" + meta["meeting_url"]).strip()
        interaction = CRMInteraction.objects.create(customer=customer, lead=customer.leads.first(), owner=request.user, channel=channel, subject=subject, body=body, scheduled_at=scheduled_at, status="scheduled" if scheduled_at else "logged", metadata=meta)
        if scheduled_at:
            FollowUp.objects.create(customer=customer, owner=request.user, title=subject or f"{interaction.get_channel_display()} follow-up", due_at=scheduled_at)
        if channel == CRMInteraction.Channel.EMAIL and customer.user.email:
            try:
                send_mail(subject or "Message from our team", body, None, [customer.user.email], fail_silently=False)
                interaction.status = "sent"; interaction.completed_at = timezone.now(); interaction.save(update_fields=["status", "completed_at"])
            except Exception as exc:
                interaction.status = "failed"; interaction.metadata = {**meta, "error": str(exc)[:500]}; interaction.save(update_fields=["status", "metadata"])
        messages.success(request, "Customer activity added to the 360° timeline.")
        return redirect("crm:customer_360", pk=customer.pk)