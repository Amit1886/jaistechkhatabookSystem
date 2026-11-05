from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.db.models.signals import post_save
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.utils import timezone


class Command(BaseCommand):
    help = "Create idempotent sample data for the CRM 360 workspace."

    def handle(self, *args, **options):
        # Disable Celery/Redis connection attempts
        import os
        os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")
        os.environ.setdefault("CELERY_RESULT_BACKEND", "cache+memory://")

        # Monkey-patch post_save.send to prevent signal handlers from failing
        post_save.send = lambda *args, **kwargs: []

        CompanySettings = self._import("core_settings.models", "CompanySettings")
        Campaign = self._import("marketing.models", "Campaign")
        Lead = self._import("leads.models", "Lead")
        LeadActivity = self._import("leads.models", "LeadActivity")
        CRMInteraction = self._import("crm.models", "CRMInteraction")
        CustomerProfile = self._import("crm.models", "CustomerProfile")
        Deal = self._import("crm.models", "Deal")
        FollowUp = self._import("crm.models", "FollowUp")
        Pipeline = self._import("crm.models", "Pipeline")
        PipelineStage = self._import("crm.models", "PipelineStage")
        Product = self._import("commerce.models", "Product")
        Warehouse = self._import("commerce.models", "Warehouse")
        Stock = self._import("commerce.models", "Stock")
        Order = self._import("commerce.models", "Order")
        OrderItem = self._import("commerce.models", "OrderItem")
        Invoice = self._import("commerce.models", "Invoice")
        Payment = self._import("commerce.models", "Payment")
        Quotation = self._import("commerce.models", "Quotation")
        Category = self._import("commerce.models", "Category")
        Plan = self._import("billing.models", "Plan")
        PaymentGateway = self._import("billing.models", "PaymentGateway")
        BillingInvoice = self._import("billing.models", "BillingInvoice")
        Party = self._import("khataapp.models", "Party")

        with transaction.atomic():
            company, _ = CompanySettings.objects.get_or_create(company_name="CRM 360 Demo Company", defaults={"mobile": "9000000100", "email": "demo-crm@example.com"})

        User = get_user_model()
        with transaction.atomic():
            admin, _ = User.objects.get_or_create(username="crm360demo", defaults={"email": "crm360demo@example.com", "mobile": "9000000100", "first_name": "Aarav", "last_name": "Sharma", "is_staff": True})
            if not admin.has_usable_password():
                admin.set_password("Demo@12345")
                admin.save(update_fields=["password"])

        with transaction.atomic():
            try:
                admin.userprofile.update(company=company, full_name="Aarav Sharma", mobile=admin.mobile)
            except Exception:
                pass

        with transaction.atomic():
            customer_user, _ = User.objects.get_or_create(username="rahul-demo-customer", defaults={"email": "rahul@example.com", "mobile": "9876543210", "first_name": "Rahul", "last_name": "Verma"})
            customer, _ = CustomerProfile.objects.get_or_create(user=customer_user, defaults={"company": company, "lifecycle_stage": "customer", "metadata": {"demo": True}})
            customer.company = company
            customer.lifecycle_stage = "customer"
            customer.save(update_fields=["company", "lifecycle_stage"])

        with transaction.atomic():
            campaign, _ = Campaign.objects.get_or_create(company=company, name="Billing Suite - Google Lead Campaign", defaults={"created_by": admin, "channel": Campaign.Channel.GOOGLE, "status": Campaign.Status.RUNNING, "budget_daily": Decimal("1500"), "budget_spent": Decimal("8400"), "ad_copy": "Upgrade your billing workflow in minutes."})

        with transaction.atomic():
            Lead.objects.update_or_create(company=company, mobile="9876543210", defaults={"name": "Rahul Verma", "email": "rahul@example.com", "source": Lead.Source.GOOGLE, "source_platform": "Google Lead Form", "assigned_to": admin, "status": Lead.Status.QUALIFIED, "score": 82, "priority": "high", "city": "Gorakhpur", "state": "Uttar Pradesh", "interaction_count": 4, "consent": True})

        with transaction.atomic():
            lead = Lead.objects.get(company=company, mobile="9876543210")
            LeadActivity.objects.get_or_create(lead=lead, activity_type="form_submission", defaults={"actor": admin, "note": "Submitted Google Lead Form - requested billing demo."})
            LeadActivity.objects.get_or_create(lead=lead, activity_type="score", defaults={"actor": admin, "note": "AI rules scored lead 82/100: Hot."})

        with transaction.atomic():
            pipeline, _ = Pipeline.objects.get_or_create(company=company, name="Sales Pipeline", defaults={"is_default": True})
        with transaction.atomic():
            stage, _ = PipelineStage.objects.get_or_create(pipeline=pipeline, name="Proposal", defaults={"probability": 70, "sort_order": 5, "color": "#7c3aed"})

        with transaction.atomic():
            Deal.objects.get_or_create(customer=customer, pipeline=pipeline, title="Billing Suite Annual Plan", defaults={"company": company, "stage": stage, "value": Decimal("36000"), "description": "Demo deal created from qualified Google lead."})

        with transaction.atomic():
            CRMInteraction.objects.get_or_create(customer=customer, subject="Discovery call completed", defaults={"lead": lead, "owner": admin, "channel": CRMInteraction.Channel.CALL, "body": "Needs GST billing, inventory and WhatsApp invoices.", "status": "completed", "completed_at": timezone.now()})
        with transaction.atomic():
            CRMInteraction.objects.get_or_create(customer=customer, subject="Product walkthrough", defaults={"lead": lead, "owner": admin, "channel": CRMInteraction.Channel.VIDEO, "body": "Demo meeting prepared.", "scheduled_at": timezone.now() + timezone.timedelta(hours=4), "status": "scheduled", "metadata": {"meeting_url": "https://meet.jit.si/billentra-crm-demo"}})

        with transaction.atomic():
            category, _ = Category.objects.get_or_create(name="Software", owner=admin, defaults={"description": "Software products"})
            product, _ = Product.objects.get_or_create(sku="BSL-001", defaults={"name": "Billing Suite License", "category": category, "price": Decimal("3000"), "stock": 100, "min_stock": 10, "unit": "license", "description": "Billing Suite License", "owner": admin, "gst_rate": Decimal("18")})

        with transaction.atomic():
            warehouse, _ = Warehouse.objects.get_or_create(name="Main Warehouse", defaults={"location": "Gorakhpur", "capacity": 1000})
        with transaction.atomic():
            Stock.objects.get_or_create(product=product, warehouse=warehouse, defaults={"quantity": 100})

        with transaction.atomic():
            party, _ = Party.objects.get_or_create(name="Rahul Verma (Demo)", defaults={"party_type": "customer"})

        party = Party.objects.get(name="Rahul Verma (Demo)")
        with transaction.atomic():
            order, _ = Order.objects.get_or_create(party=party, warehouse=warehouse, defaults={"owner": admin, "status": "confirmed", "order_type": "SALE", "placed_by": "party", "due_amount": Decimal("0"), "total_qty": Decimal("12"), "invoiced_qty": Decimal("12"), "order_source": "Manual", "discount_type": "none", "discount_value": Decimal("0"), "discount_amount": Decimal("0"), "tax_percent": Decimal("0"), "tax_amount": Decimal("0"), "festival_discount_amount": Decimal("0"), "conversion_status": "pending", "bill_sundry": [], "created_at": timezone.now()})

        with transaction.atomic():
            OrderItem.objects.get_or_create(order=order, product=product, defaults={"qty": 12, "price": Decimal("3000"), "tax_percent": Decimal("0"), "invoiced_qty": Decimal("12"), "warehouse": warehouse, "raw_name": "Billing Suite License"})

        with transaction.atomic():
            Invoice.objects.get_or_create(order=order, defaults={"gst_type": "NON_GST", "number": "INV-DEMO-001", "amount": Decimal("36000"), "status": "paid", "created_at": timezone.now()})

        invoice = Invoice.objects.get(order=order)
        with transaction.atomic():
            Payment.objects.get_or_create(invoice=invoice, defaults={"amount": Decimal("36000"), "method": "upi", "reference": "UPI-DEMO-001", "is_deleted": False, "created_at": timezone.now()})

        with transaction.atomic():
            Quotation.objects.get_or_create(party=party, defaults={"quotation_number": "QUO-DEMO-001", "date": timezone.now(), "valid_till": timezone.now() + timezone.timedelta(days=14), "status": "accepted", "total_amount": Decimal("36000"), "remarks": "Demo quotation", "warehouse": warehouse, "created_at": timezone.now()})

        with transaction.atomic():
            Plan.objects.get_or_create(name="Business Plan", defaults={"price": Decimal("2999"), "price_monthly": Decimal("2999"), "price_yearly": Decimal("29999"), "discount_percent": 0, "trial_days": 14, "active": True})
        with transaction.atomic():
            PaymentGateway.objects.get_or_create(provider="razorpay", defaults={"name": "Razorpay", "active": True})
        with transaction.atomic():
            BillingInvoice.objects.get_or_create(user=admin, plan=Plan.objects.first(), defaults={"amount": Decimal("2999"), "invoice_number": "BILL-DEMO-001", "paid": True, "status": "paid"})

        with transaction.atomic():
            FollowUp.objects.get_or_create(customer=customer, title="Schedule product demo", completed_at__isnull=True, defaults={"owner": admin, "due_at": timezone.now() + timezone.timedelta(days=1)})

        self.stdout.write(self.style.SUCCESS("CRM 360 demo ready. Login: crm360demo / Demo@12345; customer: Rahul Verma."))

    def _import(self, module_path, name):
        parts = module_path.split(".")
        mod = __import__(parts[0])
        for p in parts[1:]:
            mod = getattr(mod, p)
        return getattr(mod, name)
