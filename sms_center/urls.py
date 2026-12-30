from django.urls import path

from . import views

app_name = "sms_center"

urlpatterns = [
    path("", views.sms_dashboard, name="dashboard"),
    path("providers/", views.provider_list, name="provider_list"),
    path("providers/<int:provider_id>/", views.provider_edit, name="provider_edit"),
    path("templates/", views.template_list, name="template_list"),
    path("templates/<int:template_id>/", views.template_edit, name="template_edit"),
    path("recharge/", views.sms_dashboard, name="recharge"),
    path("recharge/checkout/", views.create_recharge_checkout, name="recharge_checkout"),
    path("recharge/confirm/", views.confirm_recharge_payment, name="recharge_confirm"),
    path("test-dispatch/", views.test_sms_dispatch, name="test_dispatch"),
]
