from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Q, Sum, Count, Avg
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import get_user_model
from django.views import View
from django.utils import timezone
from django.utils.translation import gettext as _
import secrets

from django.contrib import messages
from leads.ingestion.gateway import LeadIngestionGateway
from leads.services import promote_lead_to_crm
from crm.forms import CustomerCreateForm, CustomerUpdateForm
from crm.models import CallLog, CRMInteraction, CustomerNote, CustomerProfile, FollowUp, Pipeline, PipelineStage, Deal
from crm.serializers import CallLogSerializer, CRMInteractionSerializer, CustomerNoteSerializer, CustomerProfileSerializer, FollowUpSerializer, DealSerializer, PipelineSerializer, PipelineStageSerializer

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
    permission_scope = "customer"

    def get_permissions(self):
        return [CRMModelPermission()]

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


class CRMModelPermission(permissions.BasePermission):
    action_keys = {
        "list": "{scope}.view", "retrieve": "{scope}.view", "create": "{scope}.create",
        "update": "{scope}.edit", "partial_update": "{scope}.edit", "destroy": "{scope}.edit",
        "complete": "followup.edit",
    }

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_superuser or user.is_staff:
            return True
        scope = getattr(view, "permission_scope", "customer")
        key = self.action_keys.get(getattr(view, "action", "list"), f"{scope}.view").format(scope=scope)
        try:
            allowed = bool(user.has_permission(key))
        except Exception:
            allowed = False
        if not allowed:
            return False
        try:
            from enterprise_control.abac_service import get_effective_abac_decision
            return get_effective_abac_decision("allow", user, key).final_decision == "allow"
        except Exception:
            return True


class CustomerProfileViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    permission_scope = "customer"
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

        # Guard: if company is None, render empty dashboard gracefully
        if company is None:
            from leads.models import Lead as _Lead
            return render(request, "crm/dashboard.html", {
                "customers": [], "customer_count": 0,
                "note_count": 0, "call_count": 0, "followup_count": 0,
                "deals": [], "deal_count": 0, "pipeline_value": 0, "won_revenue": 0, "won_deals_count": 0,
                "pipelines": [], "pipeline_count": 0,
                "lead_funnel": [], "lead_total": 0, "lead_conversion_rate": 0,
                "campaign_roi_rows": [], "total_campaign_revenue": 0, "total_campaign_spend": 0,
                "overdue_followups": [], "today_followups": [], "overdue_count": 0, "today_count": 0,
                "dashboard_leads": [],
                "lead_statuses": _Lead.Status.choices if _HAS_LEADS else [],
                "lead_sources": _Lead.Source.choices if _HAS_LEADS else [],
                "interaction_channels": CRMInteraction.Channel.choices,
                "no_company": True,
            })

        customers = CustomerProfile.objects.select_related("user").filter(company=company).order_by("-id")[:8]
        scoped = CustomerProfile.objects.filter(company=company)
        deals = Deal.objects.select_related("customer", "pipeline", "stage").filter(
            customer__company=company
        ).order_by("-created_at")[:10]
        pipelines = Pipeline.objects.filter(company=company, is_active=True).order_by("name")[:5]

        # Compute real deal analytics
        deal_qs = Deal.objects.filter(customer__company=company)
        pipeline_value = deal_qs.filter(is_won=False, is_lost=False).aggregate(s=Sum("value"))["s"] or 0
        won_revenue = deal_qs.filter(is_won=True).aggregate(s=Sum("value"))["s"] or 0
        won_deals_count = deal_qs.filter(is_won=True).count()

        return render(request, "crm/dashboard.html", {
            "customers": customers,
            "customer_count": scoped.count(),
            "note_count": CustomerNote.objects.filter(customer__company=company).count(),
            "call_count": CallLog.objects.filter(customer__company=company).count(),
            "followup_count": FollowUp.objects.filter(customer__company=company, completed_at__isnull=True).count(),
            "meeting_count": CRMInteraction.objects.filter(
                customer__company=company,
                channel__in=[CRMInteraction.Channel.VIDEO, CRMInteraction.Channel.MEETING],
            ).count(),
            "recent_meetings": CRMInteraction.objects.filter(
                customer__company=company,
                channel__in=[CRMInteraction.Channel.VIDEO, CRMInteraction.Channel.MEETING],
            ).select_related("customer__user", "owner").order_by("-created_at")[:8],
            "deals": deals,
            "deal_count": deal_qs.count(),
            "pipeline_value": pipeline_value,
            "won_revenue": won_revenue,
            "won_deals_count": won_deals_count,
            "pipelines": pipelines,
            "pipeline_count": pipelines.count(),
            **self._lead_funnel_ctx(company),
            **self._campaign_roi_ctx(company),
            **self._sales_activity_ctx(company),
            "dashboard_leads": (
                Lead.objects
                .filter(company=company, is_archived=False)
                .select_related("campaign", "assigned_to", "crm_customer")
                .order_by("-created_at")[:12]
            ) if _HAS_LEADS else [],
            "lead_statuses": Lead.Status.choices if _HAS_LEADS else [],
            "lead_sources": Lead.Source.choices if _HAS_LEADS else [],
            "interaction_channels": CRMInteraction.Channel.choices,
            **self._calendar_context(company),
        })

    def _calendar_context(self, company):
        try:
            from smart_dashboard.models import Holiday, Festival
            from smart_dashboard.lifetime_calendar import ensure_lifetime_calendar_data
            from django.utils import timezone
            now = timezone.localtime(timezone.now())
            # Ensure lifetime coverage for current, surrounding and multi-year range
            for yr in range(now.year - 2, now.year + 6):
                ensure_lifetime_calendar_data(yr)

            holidays = Holiday.objects.filter(is_active=True).order_by("date")
            festivals = Festival.objects.filter(is_active=True).order_by("date")
            return {
                "crm_holidays": [
                    {"name": h.name, "date": h.date.strftime("%Y-%m-%d"), "type": h.holiday_type, "display_type": h.get_holiday_type_display(), "description": getattr(h, "description", "") or ""}
                    for h in holidays
                ],
                "crm_festivals": [
                    {"name": f.name, "date": f.date.strftime("%Y-%m-%d"), "type": f.festival_type, "icon": f.get_icon_class(), "description": getattr(f, "description", "") or ""}
                    for f in festivals
                ],
            }
        except Exception:
            return {"crm_holidays": [], "crm_festivals": []}


class LeadCreateView(LoginRequiredMixin, View):
    template_name = "crm/lead_form.html"

    def _company(self, request):
        return getattr(getattr(request.user, "userprofile", None), "company", None)

    def get(self, request):
        lead = Lead.objects.filter(pk=request.GET.get("lead_id"), company=self._company(request)).first() if _HAS_LEADS else None
        return render(request, self.template_name, {"lead": lead, "campaigns": Campaign.objects.filter(company=self._company(request)).order_by("name"), "agents": get_user_model().objects.filter(userprofile__company=self._company(request)).order_by("username"), "lead_sources": Lead.Source.choices, "lead_statuses": Lead.Status.choices})

    def post(self, request):
        company = self._company(request)
        bulk_mode = request.POST.get("bulk_mode")

        # ── 1. Paste Bulk (CSV / TSV / Line by line) ──
        if bulk_mode == "paste":
            raw_text = (request.POST.get("paste_data") or "").strip()
            if not raw_text:
                messages.error(request, "Please paste at least one line of lead data.")
                return redirect("crm:lead_create")

            import csv
            import io
            # Detect delimiter (comma, tab, pipe, semicolon)
            first_line = raw_text.splitlines()[0]
            delimiter = ","
            if "\t" in first_line:
                delimiter = "\t"
            elif "|" in first_line:
                delimiter = "|"
            elif ";" in first_line:
                delimiter = ";"

            reader = csv.reader(io.StringIO(raw_text), delimiter=delimiter)
            rows = []
            for r in reader:
                if not r or not any(x.strip() for x in r):
                    continue
                r_clean = [x.strip() for x in r]
                # If header row detected, skip
                if r_clean[0].lower() in ("name", "full name", "lead name", "customer"):
                    continue
                rows.append({
                    "name": r_clean[0] if len(r_clean) > 0 else "",
                    "mobile": r_clean[1] if len(r_clean) > 1 else "",
                    "company_name": r_clean[2] if len(r_clean) > 2 else "",
                    "email": r_clean[3] if len(r_clean) > 3 else "",
                    "city": r_clean[4] if len(r_clean) > 4 else "",
                    "source": "bulk_paste",
                })

            if not rows:
                messages.error(request, "No valid data rows found in pasted text.")
                return redirect("crm:lead_create")

            results = LeadIngestionGateway.ingest_csv(rows=rows, company=company, actor=request.user)
            messages.success(request, f"Bulk Paste Completed: {results.get('created', 0)} leads created, {results.get('merged', 0)} merged.")
            return redirect("crm:leads_unified")

        # ── 2. Add Bulk Multi-Row Grid ──
        if bulk_mode == "grid":
            names = request.POST.getlist("bulk_name[]")
            mobiles = request.POST.getlist("bulk_mobile[]")
            companies = request.POST.getlist("bulk_company[]")
            emails = request.POST.getlist("bulk_email[]")
            cities = request.POST.getlist("bulk_city[]")

            rows = []
            for i in range(len(names)):
                name = (names[i] or "").strip()
                mobile = (mobiles[i] if i < len(mobiles) else "").strip()
                comp = (companies[i] if i < len(companies) else "").strip()
                em = (emails[i] if i < len(emails) else "").strip()
                cit = (cities[i] if i < len(cities) else "").strip()
                if name or mobile:
                    rows.append({
                        "name": name,
                        "mobile": mobile,
                        "company_name": comp,
                        "email": em,
                        "city": cit,
                        "source": "bulk_grid",
                    })

            if not rows:
                messages.error(request, "Please enter at least one lead with Name or Mobile.")
                return redirect("crm:lead_create")

            results = LeadIngestionGateway.ingest_csv(rows=rows, company=company, actor=request.user)
            messages.success(request, f"Bulk Add Completed: {results.get('created', 0)} leads created, {results.get('merged', 0)} merged.")
            return redirect("crm:leads_unified")

        # ── 3. Single Lead Create / Update ──
        lead_id = request.POST.get("lead_id")
        data = {key: request.POST.get(key, "").strip() for key in ("name", "company_name", "mobile", "whatsapp_number", "email", "city", "state", "source", "status", "priority", "assigned_to", "campaign_id", "next_followup_at")}
        data["source"] = data["source"] or "manual"
        data["campaign_id"] = data["campaign_id"] or None
        data["consent"] = request.POST.get("consent") == "on"
        data["metadata"] = {"requirement": request.POST.get("requirement", "").strip(), "expected_value": request.POST.get("expected_value", "").strip(), "tags": request.POST.get("tags", "").strip()}
        if lead_id:
            lead = get_object_or_404(Lead, pk=lead_id, company=company)
            for key, value in data.items():
                if key not in {"campaign_id", "metadata", "assigned_to"} and value not in ("", None):
                    setattr(lead, key, value)
            if data["campaign_id"]:
                lead.campaign_id = data["campaign_id"]
            if data["assigned_to"]:
                lead.assigned_to_id = data["assigned_to"]
            lead.save()
            messages.success(request, "Lead updated.")
        else:
            lead, _ = LeadIngestionGateway.ingest(source=data["source"], raw_payload=data, company=company, actor=request.user)
            messages.success(request, "Lead created.")
        return redirect("crm:leads_unified")


class LeadDashboardActionView(LoginRequiredMixin, View):
    def post(self, request, pk):
        company = _get_company_for_filter(request)
        lead = get_object_or_404(Lead, pk=pk, company=company)
        action = request.POST.get("action")
        if action == "archive":
            lead.is_archived = True; lead.archived_at = timezone.now(); lead.archived_by = request.user
            lead.save(update_fields=["is_archived", "archived_at", "archived_by", "updated_at"])
            messages.success(request, f"Lead '{lead.name}' archived.")
        elif action == "restore":
            lead.is_archived = False; lead.archived_at = None; lead.archived_by = None
            lead.save(update_fields=["is_archived", "archived_at", "archived_by", "updated_at"])
            messages.success(request, f"Lead '{lead.name}' restored.")
        elif action == "convert":
            promote_lead_to_crm(lead)
            messages.success(request, f"Lead '{lead.name}' converted to CRM Customer.")
        
        next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
        if next_url:
            return redirect(next_url)
        return redirect("crm:leads_unified")


class LeadBulkImportView(LoginRequiredMixin, View):
    """Bulk import leads from CSV file with automated deduplication and column mapping."""

    def post(self, request):
        import csv
        import io
        company = _get_company_for_filter(request)
        if company is None:
            messages.error(request, "Company context required for lead import.")
            return redirect("crm:leads_unified")

        csv_file = request.FILES.get("file")
        if not csv_file:
            messages.error(request, "Please select a valid CSV file to upload.")
            return redirect("crm:leads_unified")

        if not csv_file.name.lower().endswith(".csv"):
            messages.error(request, "Only CSV format is currently supported for bulk import.")
            return redirect("crm:leads_unified")

        try:
            file_data = csv_file.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(file_data))
            rows = [row for row in reader]
        except Exception as e:
            messages.error(request, f"Failed to parse CSV file: {str(e)}")
            return redirect("crm:leads_unified")

        if not rows:
            messages.warning(request, "The uploaded CSV file is empty.")
            return redirect("crm:leads_unified")

        results = LeadIngestionGateway.ingest_csv(
            rows=rows,
            company=company,
            actor=request.user,
        )
        created = results.get("created", 0)
        merged = results.get("merged", 0)
        errors = results.get("errors", 0)

        msg = f"Bulk Import Completed: {created} new leads created, {merged} existing leads updated/merged"
        if errors:
            msg += f", {errors} skipped due to invalid data format."
            messages.warning(request, msg)
        else:
            messages.success(request, msg)

        return redirect("crm:leads_unified")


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
            party = customer.party if customer.party_id else None
            if party is None:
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

        ordered_qs = qs.order_by("-id")
        
        # Real database-backed KPI metrics for CRM Customers
        crm_aggregates = qs.aggregate(
            total_count=Count("id"),
            customers_count=Count("id", filter=Q(lifecycle_stage="customer")),
            leads_count=Count("id", filter=Q(lifecycle_stage="lead")),
            prospects_count=Count("id", filter=Q(lifecycle_stage="prospect") | Q(lifecycle_stage="opportunity")),
        )
        kpis = {
            "total_count": crm_aggregates["total_count"] or 0,
            "customers_count": crm_aggregates["customers_count"] or 0,
            "leads_count": crm_aggregates["leads_count"] or 0,
            "prospects_count": crm_aggregates["prospects_count"] or 0,
        }

        paginator = Paginator(ordered_qs, 25)
        page_number = request.GET.get("page")
        page_obj = paginator.get_page(page_number)

        # Build query string preserving active search and filter params
        params = request.GET.copy()
        params.pop("page", None)
        extra_query = params.urlencode()

        return render(request, "crm/customers_list.html", {
            "customers": page_obj.object_list,
            "page_obj": page_obj,
            "paginator": paginator,
            "is_paginated": page_obj.has_other_pages(),
            "total_count": paginator.count,
            "extra_query": extra_query,
            "q": q,
            "stage": stage,
            "kpis": kpis,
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

        ordered_qs = qs.order_by("-created_at")
        paginator = Paginator(ordered_qs, 25)
        page_number = request.GET.get("page")
        page_obj = paginator.get_page(page_number)

        params = request.GET.copy()
        params.pop("page", None)
        extra_query = params.urlencode()

        pipelines = Pipeline.objects.filter(
            company=_get_company_for_filter(request), is_active=True
        ).prefetch_related("stages").order_by("name")
        all_customers = _company_filter(
            request, CustomerProfile.objects.select_related("user")
        ).order_by("-id")[:200]
        all_deals_scoped = Deal.objects.select_related("customer", "pipeline", "stage")
        all_deals_scoped = _company_filter(request, all_deals_scoped, customer_field="customer__company")
        total_deals_count = all_deals_scoped.count()
        total_pipeline_val = all_deals_scoped.aggregate(v=Sum("value"))["v"] or 0
        won_deals_scoped = all_deals_scoped.filter(is_won=True)
        won_deals_count = won_deals_scoped.count()
        won_revenue_val = won_deals_scoped.aggregate(v=Sum("value"))["v"] or 0
        open_deals_count = all_deals_scoped.filter(is_won=False, is_lost=False).count()

        kpis = {
            "total_deals": total_deals_count,
            "open_deals": open_deals_count,
            "pipeline_value": total_pipeline_val,
            "won_deals": won_deals_count,
            "won_revenue": won_revenue_val,
        }

        return render(request, "crm/deals_list.html", {
            "deals": page_obj.object_list,
            "page_obj": page_obj,
            "paginator": paginator,
            "is_paginated": page_obj.has_other_pages(),
            "total_count": paginator.count,
            "extra_query": extra_query,
            "pipelines": pipelines,
            "all_customers": all_customers,
            "q": q,
            "pipeline_id": pipeline_id,
            "stage_id": stage_id,
            "won": won,
            "kpis": kpis,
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
        qs = CustomerNote.objects.select_related("customer", "customer__user", "author")
        notes = _company_filter(request, qs)
        q = (request.GET.get("q") or "").strip()
        if q:
            notes = notes.filter(
                Q(note__icontains=q) |
                Q(customer__user__username__icontains=q) |
                Q(customer__user__first_name__icontains=q) |
                Q(customer__user__last_name__icontains=q) |
                Q(customer__user__mobile__icontains=q) |
                Q(author__username__icontains=q)
            )
        notes = notes.order_by("-created_at")[:200]
        customers = _company_filter(request, CustomerProfile.objects.select_related("user")).order_by("-id")[:200]
        return render(request, "crm/notes_list.html", {"notes": notes, "customers": customers, "q": q})


class CallsListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = CallLog.objects.select_related("customer", "customer__user", "agent")
        calls = _company_filter(request, qs)
        q = (request.GET.get("q") or "").strip()
        direction = (request.GET.get("direction") or "").strip()
        if q:
            calls = calls.filter(
                Q(notes__icontains=q) |
                Q(outcome__icontains=q) |
                Q(customer__user__username__icontains=q) |
                Q(customer__user__first_name__icontains=q) |
                Q(customer__user__last_name__icontains=q) |
                Q(customer__user__mobile__icontains=q) |
                Q(agent__username__icontains=q)
            )
        if direction in ["inbound", "outbound"]:
            calls = calls.filter(direction=direction)
        calls = calls.order_by("-created_at")[:200]
        customers = _company_filter(request, CustomerProfile.objects.select_related("user")).order_by("-id")[:200]
        all_calls = _company_filter(request, CallLog.objects.all())
        total_calls_count = all_calls.count()
        inbound_calls_count = all_calls.filter(direction="inbound").count()
        outbound_calls_count = all_calls.filter(direction="outbound").count()
        connected_calls_count = all_calls.exclude(outcome__icontains="missed").exclude(outcome__icontains="no answer").count()

        kpis = {
            "total_calls": total_calls_count,
            "inbound_calls": inbound_calls_count,
            "outbound_calls": outbound_calls_count,
            "connected_calls": connected_calls_count,
        }

        return render(request, "crm/calls_list.html", {
            "calls": calls,
            "customers": customers,
            "q": q,
            "direction": direction,
            "kpis": kpis,
        })


class FollowUpsListView(LoginRequiredMixin, View):
    def get(self, request):
        qs = FollowUp.objects.select_related("customer", "customer__user", "owner")
        followups = _company_filter(request, qs)
        q = (request.GET.get("q") or "").strip()
        status_filter = (request.GET.get("status_filter") or "").strip()
        if q:
            followups = followups.filter(
                Q(title__icontains=q) |
                Q(notes__icontains=q) |
                Q(customer__user__username__icontains=q) |
                Q(customer__user__first_name__icontains=q) |
                Q(customer__user__last_name__icontains=q) |
                Q(customer__user__mobile__icontains=q) |
                Q(owner__username__icontains=q)
            )
        if status_filter == "open":
            followups = followups.filter(completed_at__isnull=True)
        elif status_filter == "done":
            followups = followups.filter(completed_at__isnull=False)
        followups = followups.order_by("-due_at")[:200]
        customers = _company_filter(request, CustomerProfile.objects.select_related("user")).order_by("-id")[:200]
        from django.utils import timezone
        all_followups = _company_filter(request, FollowUp.objects.all())
        total_followups_count = all_followups.count()
        open_followups_count = all_followups.filter(completed_at__isnull=True).count()
        completed_followups_count = all_followups.filter(completed_at__isnull=False).count()
        now_dt = timezone.now()
        overdue_followups_count = all_followups.filter(completed_at__isnull=True, due_at__lt=now_dt).count()

        kpis = {
            "total_followups": total_followups_count,
            "open_followups": open_followups_count,
            "completed_followups": completed_followups_count,
            "overdue_followups": overdue_followups_count,
        }

        return render(request, "crm/followups_list.html", {
            "followups": followups,
            "customers": customers,
            "q": q,
            "status_filter": status_filter,
            "kpis": kpis,
        })


class CustomerNoteViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    permission_scope = "activity"
    queryset = CustomerNote.objects.select_related("customer", "author").order_by("-id")
    serializer_class = CustomerNoteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self.require_customer_scope(serializer.validated_data["customer"])
        serializer.save(author=self.request.user)


class CallLogViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    permission_scope = "activity"
    queryset = CallLog.objects.select_related("customer", "agent").order_by("-id")
    serializer_class = CallLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self.require_customer_scope(serializer.validated_data["customer"])
        serializer.save(agent=self.request.user)


class FollowUpViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    permission_scope = "followup"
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
    permission_scope = "deal"
    queryset = Pipeline.objects.order_by("name")
    serializer_class = PipelineSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        serializer.save(company=self.require_company())


class PipelineStageViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    permission_scope = "deal"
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
    permission_scope = "deal"
    queryset = Deal.objects.select_related("customer", "pipeline", "stage").order_by("-created_at")
    serializer_class = DealSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.scope_queryset(super().get_queryset())

    def perform_create(self, serializer):
        self.require_customer_scope(serializer.validated_data["customer"])
        serializer.save()


class CRMInteractionViewSet(_CompanyScopedMixin, viewsets.ModelViewSet):
    """Full CRUD for CRM Interactions (notes, calls, emails, meetings, etc.)"""
    permission_scope = "activity"
    queryset = CRMInteraction.objects.select_related("customer", "lead", "owner").order_by("-created_at")
    serializer_class = CRMInteractionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        company = self._company()
        if company is None:
            return qs.none()
        return qs.filter(customer__company=company)

    def scope_queryset(self, qs):
        """Override: CRMInteraction uses customer__company for scoping."""
        user = self.request.user
        if user.is_superuser:
            return qs
        company = self._company()
        if company is None:
            return qs.none()
        return qs.filter(customer__company=company)

    def perform_create(self, serializer):
        customer = serializer.validated_data.get("customer")
        if customer:
            self.require_customer_scope(customer)
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Mark a scheduled interaction as completed."""
        interaction = self.get_object()
        interaction.status = "completed"
        interaction.completed_at = timezone.now()
        interaction.save(update_fields=["status", "completed_at"])
        return Response(CRMInteractionSerializer(interaction, context={"request": request}).data)


def _get_company_for_filter(request):
    try:
        profile = getattr(request.user, "userprofile", None)
        if profile is not None and getattr(profile, "company", None):
            return profile.company
    except Exception:
        pass
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT company_id FROM accounts_userprofile WHERE user_id = %s",
                [request.user.pk]
            )
            row = cursor.fetchone()
            if row and row[0]:
                from core_settings.models import CompanySettings
                co = CompanySettings.objects.filter(pk=row[0]).first()
                if co:
                    return co
    except Exception:
        pass
    # A missing company association is not permission to see the first
    # company in the database.  Callers render an empty scoped workspace
    # until the account/company relationship is configured.
    return None


def _company_filter(request, qs, customer_field="customer__company"):
    user = request.user
    if user.is_superuser:
        return qs
    company = _get_company_for_filter(request)
    if company is None:
        return qs.none()
    if qs.model is CustomerProfile:
        return qs.filter(company=company)
    return qs.filter(**{customer_field: company})

class LeadsUnifiedView(LoginRequiredMixin, View):
    """Company-scoped CRM lead inbox with server-side filters and CSV export."""

    def get(self, request):
        from django.core.paginator import Paginator
        from django.http import HttpResponse
        from leads.models import Lead

        company = _get_company_for_filter(request)

        if company is None:
            return render(request, "crm/leads_unified.html", {
                "page_obj": None, "leads": [], "filters": {},
                "campaigns": [], "agents": [],
                "lead_statuses": Lead.Status.choices,
                "lead_sources": Lead.Source.choices,
                "no_company": True,
            })

        leads = Lead.objects.select_related("assigned_to", "campaign", "crm_customer").filter(company=company)
        filters = {key: (request.GET.get(key) or "").strip() for key in ("status", "source", "assigned_to", "campaign", "pincode", "q", "priority", "score_min", "score_max", "sort")}
        if filters["status"]: leads = leads.filter(status=filters["status"])
        if filters["source"]: leads = leads.filter(source=filters["source"])
        if filters["assigned_to"]: leads = leads.filter(assigned_to_id=filters["assigned_to"])
        if filters["campaign"]: leads = leads.filter(campaign_id=filters["campaign"])
        if filters["priority"]: leads = leads.filter(priority=filters["priority"])
        if filters["score_min"]:
            try:
                leads = leads.filter(score__gte=int(filters["score_min"]))
            except ValueError:
                pass
        if filters["score_max"]:
            try:
                leads = leads.filter(score__lte=int(filters["score_max"]))
            except ValueError:
                pass
        if filters["pincode"]: leads = leads.filter(Q(pincode_text__icontains=filters["pincode"]) | Q(pincode__code__icontains=filters["pincode"]))
        if filters["q"]: leads = leads.filter(Q(name__icontains=filters["q"]) | Q(mobile__icontains=filters["q"]) | Q(email__icontains=filters["q"]) | Q(company_name__icontains=filters["q"]))
        
        sort_field = filters.get("sort") or "-created_at"
        valid_sorts = {"-created_at", "created_at", "-score", "score", "name", "-name"}
        if sort_field in valid_sorts:
            leads = leads.order_by(sort_field)
        else:
            leads = leads.order_by("-created_at")

        if request.GET.get("format") == "csv":
            import csv
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="crm-leads.csv"'
            writer = csv.writer(response)
            writer.writerow([_("ID"), _("Name"), _("Mobile"), _("Email"), _("Source"), _("Campaign"), _("Status"), _("Score"), _("Assigned"), _("Created")])
            for lead in leads[:10000]:
                writer.writerow([
                    lead.pk, lead.name, lead.mobile, lead.email, lead.source,
                    getattr(lead.campaign, "name", ""), lead.status, lead.score,
                    getattr(lead.assigned_to, "username", ""), lead.created_at.isoformat()
                ])
            return response

        page = Paginator(leads, 50).get_page(request.GET.get("page"))
        from marketing.models import Campaign
        from django.contrib.auth import get_user_model
        return render(request, "crm/leads_unified.html", {
            "page_obj": page,
            "leads": page.object_list,
            "filters": filters,
            "campaigns": Campaign.objects.filter(company=company).order_by("name"),
            "agents": get_user_model().objects.filter(userprofile__company=company).order_by("username"),
            # Pass choices explicitly so template doesn't use queryset .model accessor
            "lead_statuses": Lead.Status.choices,
            "lead_sources": Lead.Source.choices,
            "lead_priorities": getattr(Lead, "Priority", None).choices if hasattr(Lead, "Priority") else [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("urgent", "Urgent")],
        })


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
        lead = customer.leads.select_related("campaign", "assigned_to").order_by("-created_at").first()
        party = None; orders = []; invoices = []; payments = []; quotations = []; ledger_entries = []
        try:
            from khataapp.models import Party, Transaction
            user = customer.user
            q = Q()
            if getattr(user, "mobile", None):
                q |= Q(mobile=user.mobile)
            if getattr(user, "email", None):
                q |= Q(email__iexact=user.email)
            if user.get_full_name():
                q |= Q(name__iexact=user.get_full_name())
            elif user.username:
                q |= Q(name__iexact=user.username)

            if q:
                party = Party.objects.filter(q).first()
            if not party and (getattr(user, "mobile", None) or getattr(user, "email", None)):
                # Auto provision party link if none exists
                party = Party.objects.create(
                    name=user.get_full_name() or user.username,
                    mobile=getattr(user, "mobile", "") or "",
                    email=getattr(user, "email", "") or "",
                    party_type="customer",
                    owner=request.user,
                )
            if party:
                ledger_entries = Transaction.objects.filter(party=party).order_by("-date", "-id")[:50]
        except Exception:
            pass
        try:
            from commerce.models import Order, Invoice, Payment, Quotation
            if party:
                orders = Order.objects.filter(party=party).order_by("-created_at")[:25]
                invoices = Invoice.objects.filter(order__party=party).order_by("-created_at")[:25]
                payments = Payment.objects.filter(invoice__order__party=party).order_by("-created_at")[:25]
                quotations = Quotation.objects.filter(party=party).order_by("-created_at")[:25]
        except Exception:
            pass
        timeline = list(CRMInteraction.objects.filter(customer=customer).select_related("owner", "lead").order_by("-created_at")[:30])
        return render(request, self.template_name, {
            "customer": customer,
            "lead": lead,
            "party": party,
            "deals": customer.deals.select_related("pipeline", "stage").order_by("-created_at")[:15],
            "followups": customer.followups.filter(completed_at__isnull=True).order_by("due_at")[:15],
            "interactions": timeline,
            "activities": lead.activities.select_related("actor").order_by("-created_at")[:20] if lead else [],
            "orders": orders,
            "invoices": invoices,
            "payments": payments,
            "quotations": quotations,
            "ledger_entries": ledger_entries,
            # Explicit choices so template doesn't use list .model accessor
            "interaction_channels": CRMInteraction.Channel.choices,
        })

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
        provider = (request.POST.get("provider") or "jitsi").strip().lower()
        custom_meeting_url = (request.POST.get("meeting_url") or "").strip()
        recording_url = (request.POST.get("recording_url") or "").strip()
        meta = {}
        if channel in (CRMInteraction.Channel.VIDEO, CRMInteraction.Channel.MEETING):
            meta["provider"] = provider
            meta["provider_name"] = "Jitsi Meet" if provider == "jitsi" else ("Google Meet" if provider == "google_meet" else "Zoom")
            if custom_meeting_url:
                meta["meeting_url"] = custom_meeting_url
            elif provider == "jitsi":
                meta["meeting_url"] = f"https://meet.jit.si/billentra-crm-cust-{customer.pk}-{uuid4().hex[:8]}"
            elif provider == "google_meet":
                meta["meeting_url"] = "https://meet.google.com/new"
            elif provider == "zoom":
                meta["meeting_url"] = "https://zoom.us/start/videomeeting"
            else:
                meta["meeting_url"] = f"https://meet.jit.si/billentra-crm-demo"

            if recording_url:
                meta["recording_url"] = recording_url
            body = (body + "\nRoom Link: " + meta["meeting_url"]).strip()
            if recording_url:
                body = (body + f"\n🎥 Recording: {recording_url}").strip()
        interaction = CRMInteraction.objects.create(
            customer=customer,
            lead=customer.leads.first(),
            owner=request.user,
            channel=channel,
            subject=subject,
            body=body,
            scheduled_at=scheduled_at,
            status="completed" if (recording_url and not scheduled_at) else ("scheduled" if scheduled_at else "logged"),
            metadata=meta
        )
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


# ──────────────────────────────────────────────────────────────────────────────
# Django HTML form-handler views (called by modal forms in the templates)
# ──────────────────────────────────────────────────────────────────────────────

class CustomerCreateView(LoginRequiredMixin, View):
    """Create a new CRM customer via HTML form."""
    template_name = "crm/customer_form.html"

    def _company(self, request):
        return getattr(getattr(request.user, "userprofile", None), "company", None)

    def get(self, request):
        from crm.forms import CustomerCreateForm
        return render(request, self.template_name, {"form": CustomerCreateForm()})

    def post(self, request):
        from crm.forms import CustomerCreateForm
        from django.contrib.auth import get_user_model as _get_user_model
        User = _get_user_model()
        form = CustomerCreateForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})
        company = form.cleaned_data.get("company") or self._company(request)
        # Create user
        username = request.POST.get("username", "").strip()
        email = form.cleaned_data.get("email", "")
        if not username:
            username = email.split("@")[0] if "@" in email else f"customer_{timezone.now().timestamp():.0f}"
        # Ensure unique username
        base = username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base}_{counter}"
            counter += 1
        user = User.objects.create_user(
            username=username,
            email=email,
            first_name=form.cleaned_data.get("first_name", ""),
            last_name=form.cleaned_data.get("last_name", ""),
            password=secrets.token_urlsafe(16),
        )
        try:
            mobile = form.cleaned_data.get("mobile", "")
            if mobile and hasattr(user, "mobile"):
                user.mobile = mobile
                user.save(update_fields=["mobile"])
        except Exception:
            pass
        is_staff = request.POST.get("is_staff") == "on"
        if is_staff:
            user.is_staff = True
            user.save(update_fields=["is_staff"])
        CustomerProfile.objects.create(
            user=user,
            company=company,
            lifecycle_stage=form.cleaned_data.get("lifecycle_stage", ""),
        )
        messages.success(request, f"Customer '{user.get_full_name() or user.username}' created successfully.")
        return redirect("crm:customers_list")


class NoteCreateView(LoginRequiredMixin, View):
    """Handle note creation from the modal form on Notes list page."""

    def post(self, request):
        customer_id = request.POST.get("customer")
        note_text = (request.POST.get("note") or "").strip()
        if not customer_id or not note_text:
            messages.error(request, "Customer and note text are required.")
            return redirect("crm:notes_list")
        company = _get_company_for_filter(request)
        customer = get_object_or_404(CustomerProfile, pk=customer_id)
        if not request.user.is_superuser and company and customer.company_id != getattr(company, "pk", None):
            messages.error(request, "You do not have permission to add a note for this customer.")
            return redirect("crm:notes_list")
        CustomerNote.objects.create(customer=customer, author=request.user, note=note_text)
        messages.success(request, "Note added successfully.")
        return redirect("crm:notes_list")


class CallCreateView(LoginRequiredMixin, View):
    """Handle call log creation from the modal form on Calls list page."""

    def post(self, request):
        customer_id = request.POST.get("customer")
        direction = request.POST.get("direction", "outbound")
        if direction not in ("outbound", "inbound"):
            direction = "outbound"
        try:
            duration_seconds = int(request.POST.get("duration_seconds") or 0)
        except (ValueError, TypeError):
            duration_seconds = 0
        outcome = (request.POST.get("outcome") or "").strip()[:80]
        note = (request.POST.get("note") or "").strip()
        if not customer_id:
            messages.error(request, "Customer is required to log a call.")
            return redirect("crm:calls_list")
        company = _get_company_for_filter(request)
        customer = get_object_or_404(CustomerProfile, pk=customer_id)
        if not request.user.is_superuser and company and customer.company_id != getattr(company, "pk", None):
            messages.error(request, "You do not have permission to log a call for this customer.")
            return redirect("crm:calls_list")
        CallLog.objects.create(
            customer=customer,
            agent=request.user,
            direction=direction,
            duration_seconds=duration_seconds,
            outcome=outcome,
            note=note,
        )
        messages.success(request, "Call logged successfully.")
        return redirect("crm:calls_list")


class FollowUpCreateView(LoginRequiredMixin, View):
    """Handle follow-up creation via GET form or POST submission."""
    template_name = "crm/followup_form.html"

    def get(self, request):
        company = _get_company_for_filter(request)
        customers = _company_filter(request, CustomerProfile.objects.select_related("user")).order_by("-id")[:300]
        date_param = (request.GET.get("date") or "").strip()
        default_due_at = ""
        if date_param:
            default_due_at = f"{date_param}T10:00"
        selected_customer_id = None
        try:
            if request.GET.get("customer"):
                selected_customer_id = int(request.GET.get("customer"))
        except (ValueError, TypeError):
            pass

        return render(request, self.template_name, {
            "customers": customers,
            "default_due_at": default_due_at,
            "selected_customer_id": selected_customer_id,
        })

    def post(self, request):
        customer_id = request.POST.get("customer")
        title = (request.POST.get("title") or "").strip()
        due_at_str = (request.POST.get("due_at") or "").strip()
        notes = (request.POST.get("notes") or "").strip()
        if not customer_id or not title or not due_at_str:
            messages.error(request, "Customer, title and due date are required.")
            return redirect("crm:followups_list")
        from django.utils.dateparse import parse_datetime
        due_at = parse_datetime(due_at_str)
        if due_at is None:
            messages.error(request, "Invalid due date format.")
            return redirect("crm:followups_list")
        company = _get_company_for_filter(request)
        customer = get_object_or_404(CustomerProfile, pk=customer_id)
        if not request.user.is_superuser and company and customer.company_id != getattr(company, "pk", None):
            messages.error(request, "You do not have permission to schedule a follow-up for this customer.")
            return redirect("crm:followups_list")
        FollowUp.objects.create(customer=customer, owner=request.user, title=title, due_at=due_at, notes=notes)
        messages.success(request, "Follow-up scheduled successfully.")
        return redirect("crm:followups_list")


class FollowUpCompleteView(LoginRequiredMixin, View):
    """Mark a follow-up as done (handles HTML form POST from followups list)."""

    def post(self, request, pk):
        company = _get_company_for_filter(request)
        followup = get_object_or_404(FollowUp, pk=pk)
        if not request.user.is_superuser and company and followup.customer.company_id != getattr(company, "pk", None):
            messages.error(request, "You do not have permission to update this follow-up.")
            return redirect("crm:followups_list")
        followup.mark_done()
        messages.success(request, "Follow-up marked as completed.")
        return redirect("crm:followups_list")


class MeetingActionView(LoginRequiredMixin, View):
    """
    Launch & log virtual video conferences (Jitsi Meet, Google Meet, Zoom)
    with customers, leads, or deals. Stores audit trail, recordings, notes,
    duration, and updates lead activity and follow-ups.
    """

    def post(self, request):
        from uuid import uuid4
        from django.utils import timezone
        from django.utils.dateparse import parse_datetime
        from crm.models import CRMInteraction
        try:
            from leads.models import Lead, LeadActivity
        except ImportError:
            Lead, LeadActivity = None, None

        company = _get_company_for_filter(request)
        provider = (request.POST.get("provider") or "jitsi").strip().lower()
        customer_id = request.POST.get("customer_id") or None
        lead_id = request.POST.get("lead_id") or None
        deal_id = request.POST.get("deal_id") or None
        action_type = request.POST.get("action_type") or "launch"  # launch | log
        topic = (request.POST.get("topic") or "Client Video Meeting").strip()[:200]
        scheduled_at_str = (request.POST.get("scheduled_at") or "").strip()
        custom_meeting_url = (request.POST.get("meeting_url") or "").strip()
        recording_url = (request.POST.get("recording_url") or "").strip()
        notes = (request.POST.get("notes") or "").strip()
        try:
            duration_minutes = int(request.POST.get("duration_minutes") or 0)
        except (ValueError, TypeError):
            duration_minutes = 0

        customer = None
        lead = None
        deal = None

        if customer_id:
            try:
                customer = CustomerProfile.objects.select_related("user").get(pk=customer_id)
                if not request.user.is_superuser and company and customer.company_id != getattr(company, "pk", None):
                    customer = None
            except CustomerProfile.DoesNotExist:
                customer = None

        if lead_id and Lead:
            try:
                lead = Lead.objects.get(pk=lead_id)
                if not request.user.is_superuser and company and lead.company_id != getattr(company, "pk", None):
                    lead = None
                if not customer and getattr(lead, "crm_customer", None):
                    customer = lead.crm_customer
            except Exception:
                lead = None

        if deal_id:
            try:
                deal = Deal.objects.select_related("customer").get(pk=deal_id)
                if not customer and deal.customer:
                    customer = deal.customer
            except Exception:
                deal = None

        if not customer and not lead:
            # Fallback to any customer from company if none specified
            customer = CustomerProfile.objects.filter(company=company).first() if company else CustomerProfile.objects.first()

        # Build Meeting URL based on provider
        token = uuid4().hex[:8]
        target_slug = f"cust-{customer.pk}" if customer else (f"lead-{lead.pk}" if lead else "demo")
        if custom_meeting_url:
            meeting_url = custom_meeting_url
        elif provider == "jitsi":
            # Billentra Jitsi Room
            meeting_url = f"https://meet.jit.si/billentra-crm-{target_slug}-{token}"
        elif provider == "google_meet":
            # Google Meet direct launcher
            meeting_url = "https://meet.google.com/new"
        elif provider == "zoom":
            # Zoom video launcher
            meeting_url = "https://zoom.us/start/videomeeting"
        else:
            meeting_url = f"https://meet.jit.si/billentra-crm-demo"

        meta = {
            "provider": provider,
            "provider_name": "Jitsi Meet" if provider == "jitsi" else ("Google Meet" if provider == "google_meet" else "Zoom"),
            "meeting_url": meeting_url,
            "recording_url": recording_url,
            "duration_minutes": duration_minutes,
            "topic": topic,
            "logged_via": "CRM Meeting Studio",
        }
        if deal:
            meta["deal_id"] = deal.pk
            meta["deal_title"] = deal.title

        scheduled_at = parse_datetime(scheduled_at_str) if scheduled_at_str else None
        status = "completed" if (action_type == "log" or recording_url) else ("scheduled" if scheduled_at else "in_progress")
        completed_at = timezone.now() if status == "completed" else None

        body_content = f"Meeting Topic: {topic}\nProvider: {meta['provider_name']}\nRoom Link: {meeting_url}"
        if recording_url:
            body_content += f"\n🎥 Recording Available: {recording_url}"
        if duration_minutes:
            body_content += f"\nDuration: {duration_minutes} minutes"
        if notes:
            body_content += f"\n\nNotes & Discussion:\n{notes}"

        # 1. Create or link CRMInteraction
        interaction = None
        if customer:
            interaction = CRMInteraction.objects.create(
                customer=customer,
                lead=lead or customer.leads.first(),
                owner=request.user,
                channel=CRMInteraction.Channel.VIDEO,
                subject=f"[{meta['provider_name']}] {topic}",
                body=body_content.strip(),
                scheduled_at=scheduled_at,
                completed_at=completed_at,
                status=status,
                metadata=meta,
            )

            # Auto schedule FollowUp if scheduled in advance
            if scheduled_at:
                FollowUp.objects.create(
                    customer=customer,
                    owner=request.user,
                    title=f"Video Meet ({meta['provider_name']}): {topic}",
                    due_at=scheduled_at,
                    notes=f"Join link: {meeting_url}",
                )

        # 2. Record LeadActivity if lead is associated
        if lead and LeadActivity:
            LeadActivity.objects.create(
                lead=lead,
                actor=request.user,
                activity_type="meeting",
                note=f"Video Meeting via {meta['provider_name']}: {topic}. Link: {meeting_url}" + (f" | Recording: {recording_url}" if recording_url else ""),
            )

        # If AJAX request, return JSON with meeting info
        if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.POST.get("format") == "json":
            from django.http import JsonResponse
            return JsonResponse({
                "status": "success",
                "meeting_url": meeting_url,
                "provider": provider,
                "provider_name": meta["provider_name"],
                "interaction_id": interaction.pk if interaction else None,
                "recording_url": recording_url,
                "message": f"{meta['provider_name']} created and logged successfully.",
            })

        messages.success(request, f"{meta['provider_name']} link generated and meeting activity logged successfully.")

        # Determine redirect destination
        next_url = request.POST.get("next")
        if next_url:
            return redirect(next_url)
        if customer:
            return redirect("crm:customer_360", pk=customer.pk)
        if lead:
            return redirect("crm:leads_unified")
        return redirect("crm:dashboard")
