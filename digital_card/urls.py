from django.urls import path
from .views import (
    CardDashboardListView,
    CardCreateView,
    CardEditorView,
    CardBlockToggleAPI,
    CardBlockReorderAPI,
    CardBlockConfigUpdateAPI,
    CardQRDownloadView,
    CardQRRegenerateAPI,
    NFCManagementAPI,
    PhysicalCardOrderView,
    CardOrderPaymentVerifyView,
    CustomerStatementView,
    ShopNFCTapView,
    CardAIDesignerAPI,
)

app_name = "digital_card"

urlpatterns = [
    path("", CardDashboardListView.as_view(), name="card_list"),
    path("create/", CardCreateView.as_view(), name="card_create"),
    path("<int:pk>/edit/", CardEditorView.as_view(), name="card_edit"),
    path("<int:pk>/blocks/<int:block_id>/toggle/", CardBlockToggleAPI.as_view(), name="block_toggle"),
    path("<int:pk>/blocks/<int:block_id>/config/", CardBlockConfigUpdateAPI.as_view(), name="block_config"),
    path("<int:pk>/blocks/reorder/", CardBlockReorderAPI.as_view(), name="block_reorder"),
    path("<int:pk>/qr/download/", CardQRDownloadView.as_view(), name="qr_download"),
    path("<int:pk>/regenerate-qr/", CardQRRegenerateAPI.as_view(), name="qr_regenerate"),
    path("<int:pk>/nfc/manage/", NFCManagementAPI.as_view(), name="nfc_manage"),
    path("<int:pk>/order-card/", PhysicalCardOrderView.as_view(), name="order_physical_card"),
    path("<int:pk>/order-card/verify/", CardOrderPaymentVerifyView.as_view(), name="card_order_payment_verify"),
    path("<int:pk>/ai-designer/", CardAIDesignerAPI.as_view(), name="ai_designer"),
    path("customer/statement/", CustomerStatementView.as_view(), name="customer_statement"),
    path("shop-point/<str:point_uid>/", ShopNFCTapView.as_view(), name="shop_nfc_tap"),
]

