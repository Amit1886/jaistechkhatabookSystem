def dashboard_hub(request):
    company = _get_company(request)
    
    pipeline_qs = Pipeline.objects.filter(is_active=True)
    deal_qs = Deal.objects.all()
    customer_qs = CustomerProfile.objects.all()

    # Scope by company if user belongs to a specific company and is not superuser
    if company and not request.user.is_superuser:
        pipeline_qs = pipeline_qs.filter(Q(company=company) | Q(company__isnull=True))
        deal_qs = deal_qs.filter(Q(company=company) | Q(company__isnull=True))
        customer_qs = customer_qs.filter(Q(company=company) | Q(company__isnull=True))
    elif not request.user.is_superuser and not company:
        # User has no company and not superuser: empty scope
        pipeline_qs = pipeline_qs.none()
        deal_qs = deal_qs.none()
        customer_qs = customer_qs.none()

    pipeline_count = pipeline_qs.count()
    pipelines = pipeline_qs.order_by("name")[:6]

    deal_count = deal_qs.count()
    deals = deal_qs.select_related("stage", "pipeline", "customer__user").order_by("-created_at")[:10]
    total_pipeline_value = deal_qs.aggregate(total=Sum("value"))["total"] or 0

    customer_count = customer_qs.count()
    customers = customer_qs.select_related("user", "party").order_by("-id")[:8]

    return render(request, "enterprise_control_center/admin/dashboard_hub.html", {
        "company": company,
        "pipelines": pipelines,
        "pipeline_count": pipeline_count,
        "deals": deals,
        "deal_count": deal_count,
        "total_pipeline_value": total_pipeline_value,
        "customers": customers,
        "customer_count": customer_count,
    })
