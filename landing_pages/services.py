"""
landing_pages/services.py — Phase 9 Landing Page helpers
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _get_client_ip(request):
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def extract_utm(request) -> dict:
    """Pull UTM + click-id params from GET query string."""
    params = request.GET
    return {
        "utm_source":   params.get("utm_source", ""),
        "utm_medium":   params.get("utm_medium", ""),
        "utm_campaign": params.get("utm_campaign", ""),
        "utm_content":  params.get("utm_content", ""),
        "utm_term":     params.get("utm_term", ""),
        "gclid":        params.get("gclid", ""),
        "fbclid":       params.get("fbclid", ""),
        "referrer":     request.META.get("HTTP_REFERER", ""),
    }


def track_view(page, request) -> None:
    """Record a page view with UTM attribution (async-safe)."""
    from landing_pages.models import LandingPage, LandingPageView
    utm = extract_utm(request)
    try:
        LandingPageView.objects.create(
            page=page,
            utm_source=utm["utm_source"],
            utm_medium=utm["utm_medium"],
            utm_campaign=utm["utm_campaign"],
            ip_address=_get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
        )
        LandingPage.objects.filter(pk=page.pk).update(
            views_count=page.views_count + 1
        )
    except Exception as exc:
        logger.warning("track_view failed: %s", exc)


def submit_from_landing_page(page, form, data: dict, request=None) -> dict:
    """
    Handle a lead form submission from inside a landing page.
    Stores full UTM attribution on LandingPageSubmission.
    """
    from lead_forms.services import submit_form
    from landing_pages.models import LandingPage, LandingPageSubmission

    utm = extract_utm(request) if request else {}
    # Pass UTM into the form data
    merged = {**data, **utm}
    result = submit_form(form=form, data=merged, request=request)

    if result.get("submission"):
        try:
            lp_sub = LandingPageSubmission.objects.create(
                page=page,
                lead=result.get("lead"),
                lead_form_submission=result.get("submission"),
                utm_source=utm.get("utm_source", ""),
                utm_medium=utm.get("utm_medium", ""),
                utm_campaign=utm.get("utm_campaign", ""),
                utm_content=utm.get("utm_content", ""),
                utm_term=utm.get("utm_term", ""),
                referrer=utm.get("referrer", ""),
                gclid=utm.get("gclid", ""),
                fbclid=utm.get("fbclid", ""),
                ip_address=_get_client_ip(request) if request else None,
                user_agent=request.META.get("HTTP_USER_AGENT", "")[:500] if request else "",
                is_duplicate=not result.get("created", False),
            )
            LandingPage.objects.filter(pk=page.pk).update(
                submissions_count=page.submissions_count + 1
            )
            result["lp_submission"] = lp_sub
        except Exception as exc:
            logger.warning("LandingPageSubmission create failed: %s", exc)

    return result


def duplicate_page(page, new_title: str = None):
    """Clone a landing page with all its sections."""
    from landing_pages.models import LandingPage, LandingPageSection

    new_page = LandingPage.objects.create(
        company=page.company,
        created_by=page.created_by,
        campaign=page.campaign,
        title=new_title or f"Copy of {page.title}",
        meta_title=page.meta_title,
        meta_description=page.meta_description,
        brand_color=page.brand_color,
        background_color=page.background_color,
        font_family=page.font_family,
        custom_css=page.custom_css,
        utm_tracking_enabled=page.utm_tracking_enabled,
        is_published=False,
    )

    for section in page.sections.all():
        LandingPageSection.objects.create(
            page=new_page,
            section_type=section.section_type,
            order=section.order,
            is_visible=section.is_visible,
            config=section.config,
            lead_form=section.lead_form,
        )

    return new_page
