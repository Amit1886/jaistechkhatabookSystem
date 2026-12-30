from django.urls import path
from . import views
from .views import (
    sales_voucher_detail,
     )
from . import views_bulk



app_name = "commerce"

urlpatterns = [
    # ------------------- Dashboard -------------------
    path("dashboard/", views.user_commerce_dashboard, name="User_dashboard"),
    path("user-dashboard/", views.user_commerce_dashboard, name="user_commerce_dashboard"),


    # ------------------- Products -------------------
    path("add-category/", views.add_category, name="add_category"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
    path("add-product/", views.add_product, name="add_product"),
    path("products/", views.product_list, name="product_list"),
    path("products/bulk-upload/", views_bulk.product_bulk_upload, name="product_bulk_upload"),
    path("products/sample-csv/", views_bulk.product_sample_csv, name="product_sample_csv"),
    path("products/<int:id>/",views.product_detail,name="product_detail"),
    path("products/new/", views.product_create, name="product_create"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"),

    # ---------------- PRODUCT MANAGEMENT ----------------
    path("product/add/", views.add_product, name="add_product"),
    path("add-payment/", views.add_payment, name="add_payment"),
    path("add-stock/", views.add_stock, name="add_stock"),


   # ------------------- Warehouses -------------------
    path("add-warehouse/", views.add_warehouse, name="add_warehouse"),
    path("warehouses/", views.warehouse_list, name="warehouse_list"),
    path("warehouses/<int:pk>/", views.warehouse_view, name="warehouse_view"),
    path("warehouses/new/", views.warehouse_create, name="warehouse_create"),
    path("warehouses/<int:pk>/edit/", views.warehouse_edit, name="warehouse_edit"),
    path("warehouses/<int:pk>/delete/", views.warehouse_delete, name="warehouse_delete"),
    path("warehouses/groups/", views.warehouse_group_list, name="warehouse_group_list"),
    path("inventory/units/", views.unit_list, name="unit_list"),
    path("inventory/unit-conversions/", views.unit_conversion_list, name="unit_conversion_list"),
    path("inventory/unit-conversions/new/", views.unit_conversion_create, name="unit_conversion_create"),
    path("inventory/unit-conversions/<int:pk>/edit/", views.unit_conversion_edit, name="unit_conversion_edit"),
    path("inventory/unit-conversions/<int:pk>/delete/", views.unit_conversion_delete, name="unit_conversion_delete"),

    # Smart Barcode Scanner & Fast POS Checkout (Step 33)
    path("sales/voucher/api/barcode-lookup/", views.barcode_lookup_api, name="voucher_barcode_lookup_api"),
    path("sales/voucher/api/settings/", views.scanner_billing_settings_api, name="voucher_scanner_settings_api"),
    path("sales/voucher/api/quick-payment/", views.quick_checkout_payment_api, name="voucher_quick_checkout_payment_api"),

    # ------------------- Orders -------------------
    path("add-order/", views.add_order, name="add_order"),
    path("orders/new/", views.add_order, name="order_create"),
    # New flow alias: Quotation -> Order
    path("sales/order/create/", views.add_order, name="sales_order_create"),
    path("view-order/<int:order_id>/", views.view_order, name="view_order"),
    path("get-price/<int:pk>/", views.get_product_price, name="get_price"),
    path("api/product-stock/<int:product_id>/", views.get_product_stock, name="get_product_stock"),
    path('download-invoice/<int:order_id>/', views.download_invoice, name='download_invoice'),
    path("orders/", views.order_list, name="order_list"),
    path('orders/sales/', views.sales_order_list, name='sales_order_list'),
    path('orders/sales/<int:order_id>/', views.sales_order_detail, name='sales_order_detail'),
    path('orders/purchase/', views.purchase_order_list, name='purchase_order_list'),
    path('orders/purchase/create/', views.purchase_order_create, name='purchase_order_create'),
    path('orders/purchase/<int:order_id>/edit/', views.purchase_order_edit, name='purchase_order_edit'),
    path('orders/purchase/<int:order_id>/print/', views.purchase_order_print, name='purchase_order_print'),
    path("orders/<int:order_id>/share/", views.order_create_share_link, name="order_create_share_link"),
    path("orders/share/<uuid:share_id>/revoke/", views.order_revoke_share_link, name="order_revoke_share_link"),
    path("orders/<int:order_id>/<str:action>/",views.order_action,name="order_action"),
    path("orders/<int:pk>/", views.order_detail, name="order_detail"),
    # ------------------- Quotations -------------------
    path("quotations/", views.QuotationListView.as_view(), name="quotation_list"),
    path("quotations/new/", views.QuotationCreateView.as_view(), name="quotation_new"),
    path("quotations/create/", views.QuotationCreateView.as_view(), name="quotation_create"),
    path("quotations/<int:pk>/", views.QuotationDetailView.as_view(), name="quotation_detail"),
    path("quotations/<int:pk>/print/", views.quotation_print, name="quotation_print"),
    path("quotations/<int:pk>/edit/", views.QuotationUpdateView.as_view(), name="quotation_edit"),
    path("quotations/<int:pk>/<str:action>/", views.quotation_action, name="quotation_action"),
    # Sales voucher (order -> voucher conversion)
    path("sales/voucher/create/", views.SalesVoucherCreateView.as_view(), name="sales_voucher_create"),
    # Legacy route kept for old deep-links
    path("sales/voucher/create/<int:order_id>/", views.sales_voucher_create, name="sales_voucher_create_legacy"),
    # Busy/Tally-style blank voucher entry grid (creates Order + Invoice)
    path("sales/voucher/entry/", views.sales_voucher_quick_create, name="sales_voucher_quick_create"),
    path("sales/voucher/list/", views.voucher_list, name="voucher_list"),
    path("sales/voucher/<int:invoice_no>/approve/", views.sales_voucher_approve, name="sales_voucher_approve"),
    path("sales/voucher/<int:invoice_no>/", sales_voucher_detail, name="sales_voucher_detail"),
    path("sales/voucher/<int:invoice_no>/print/", views.sales_voucher_print, name="sales_voucher_print"),
    path("sales/voucher/<int:invoice_no>/download/", views.sales_voucher_download, name="sales_voucher_download"),
    path("invoices/add/", views.add_invoice, name="add_invoice"),
    path("invoices/", views.invoice_list, name="invoice_list"),
    path("invoices/<int:invoice_id>/", views.invoice_view, name="invoice_view"),
    path("invoices/<int:invoice_id>/print/", views.invoice_print, name="invoice_print"),
    path("sales-returns/", views.sales_return_list, name="sales_return_list"),
    path("sales-returns/create/", views.sales_return_create, name="sales_return_create"),
    path("sales-returns/<int:return_id>/", views.sales_return_detail, name="sales_return_detail"),
    path("sales-returns/<int:return_id>/action/<str:action>/", views.sales_return_action, name="sales_return_action"),
    path("sales-returns/<int:return_id>/print/", views.sales_return_print, name="sales_return_print"),
    path("api/sales-returns/", views.sales_return_api_list, name="sales_return_api_list"),
    path("api/sales-returns/<int:return_id>/", views.sales_return_api_detail, name="sales_return_api_detail"),
    path("purchase-returns/", views.purchase_return_list, name="purchase_return_list"),
    path("purchase-returns/create/", views.purchase_return_create, name="purchase_return_create"),
    path("purchase-returns/<int:return_id>/", views.purchase_return_detail, name="purchase_return_detail"),
    path("purchase-returns/<int:return_id>/action/<str:action>/", views.purchase_return_action, name="purchase_return_action"),
    path("purchase-returns/<int:return_id>/print/", views.purchase_return_print, name="purchase_return_print"),
    path("api/purchase-returns/", views.purchase_return_api_list, name="purchase_return_api_list"),
    path("api/purchase-returns/<int:return_id>/", views.purchase_return_api_detail, name="purchase_return_api_detail"),
    path("returns/<int:note_id>/print/", views.return_note_print, name="return_note_print"),
    path("credit-notes/", views.credit_note_list, name="credit_note_list"),
    path("credit-notes/create/", views.credit_note_create, name="credit_note_create"),
    path("credit-notes/<int:note_id>/", views.credit_note_detail, name="credit_note_detail"),
    path("credit-notes/<int:note_id>/action/<str:action>/", views.credit_note_action, name="credit_note_action"),
    path("credit-notes/<int:note_id>/print/", views.credit_note_print, name="credit_note_print"),
    path("api/credit-notes/", views.credit_note_api_list, name="credit_note_api_list"),
    path("api/credit-notes/<int:note_id>/", views.credit_note_api_detail, name="credit_note_api_detail"),
    path("debit-notes/", views.debit_note_list, name="debit_note_list"),
    path("debit-notes/create/", views.debit_note_create, name="debit_note_create"),
    path("debit-notes/<int:note_id>/", views.debit_note_detail, name="debit_note_detail"),
    path("debit-notes/<int:note_id>/action/<str:action>/", views.debit_note_action, name="debit_note_action"),
    path("debit-notes/<int:note_id>/print/", views.debit_note_print, name="debit_note_print"),
    path("api/debit-notes/", views.debit_note_api_list, name="debit_note_api_list"),
    path("api/debit-notes/<int:note_id>/", views.debit_note_api_detail, name="debit_note_api_detail"),
    path("payments/", views.payment_list, name="payment_list"),
    path("payments/bulk-upload/", views_bulk.payment_bulk_upload, name="payment_bulk_upload"),
    path("payments/sample-csv/", views_bulk.payment_sample_csv, name="payment_sample_csv"),
    path("payments/<int:payment_id>/", views.payment_view, name="payment_view"),
    path("payments/<int:payment_id>/edit/", views.payment_edit, name="payment_edit"),
    path("payments/<int:payment_id>/delete/", views.payment_delete, name="payment_delete"),

    # ------------------- WhatsApp Orders -------------------
    path("whatsapp/inbox/", views.whatsapp_order_inbox, name="whatsapp_order_inbox"),
    path("whatsapp/inbox/<int:inbox_id>/<str:action>/", views.whatsapp_order_action, name="whatsapp_order_action"),

    # ------------------- Chat -------------------
    path("add-chat-thread/", views.add_chat_thread, name="add_chat_thread"),
    path("add-chat-message/", views.add_chat_message, name="add_chat_message"),
    path("chat/<int:thread_id>/", views.chat_room, name="chat_room"),
    path("api/chat/<int:thread_id>/messages/", views.api_chat_messages, name="api_chat_messages"),
    path("api/chat/<int:thread_id>/send/", views.api_chat_send, name="api_chat_send"),

    # ------------------- Coupons -------------------
    path("coupons/", views.coupon_list, name="coupon_list"),
    path("coupons/create/", views.coupon_create, name="coupon_create"),
    path("coupons/<int:pk>/edit/", views.coupon_edit, name="coupon_edit"),
    path("coupons/<int:pk>/delete/", views.coupon_delete, name="coupon_delete"),
    path("user-coupons/", views.user_coupon_list, name="user_coupon_list"),
    path("apply-coupon/", views.apply_coupon, name="apply_coupon"),
    path("spin-wheel/", views.spin_wheel, name="spin_wheel"),
    path("scratch-card/", views.scratch_card, name="scratch_card"),
    path("dashboard-with-coupons/", views.dashboard_with_coupons, name="dashboard_with_coupons"),


    # ------------------- AI Reorder Planner -------------------
    path("ai/reorder-plan/", views.ai_reorder_plan_view, name="ai_reorder_plan"),
    path("ai/supplier-po/", views.supplier_po_view, name="supplier_po"),

    # ------------------- Delivery Challans (Batch 4.8) -------------------
    path("challans/", views.delivery_challan_list, name="delivery_challan_list"),
    path("challans/create/", views.delivery_challan_create, name="delivery_challan_create"),
    path("challans/<int:challan_id>/", views.delivery_challan_detail, name="delivery_challan_detail"),
    path("challans/<int:challan_id>/issue/", views.delivery_challan_issue, name="delivery_challan_issue"),
    path("challans/<int:challan_id>/cancel/", views.delivery_challan_cancel, name="delivery_challan_cancel"),
    path("challans/<int:challan_id>/print/", views.delivery_challan_print, name="delivery_challan_print"),

    # ------------------- Transport Receipts (Batch 5.2) -------------------
    path("transport-receipts/", views.transport_receipt_list, name="transport_receipt_list"),
    path("transport-receipts/create/", views.transport_receipt_create, name="transport_receipt_create"),
    path("transport-receipts/<int:receipt_id>/", views.transport_receipt_detail, name="transport_receipt_detail"),
    path("transport-receipts/<int:receipt_id>/edit/", views.transport_receipt_edit, name="transport_receipt_edit"),
    path("transport-receipts/<int:receipt_id>/issue/", views.transport_receipt_issue, name="transport_receipt_issue"),
    path("transport-receipts/<int:receipt_id>/cancel/", views.transport_receipt_cancel, name="transport_receipt_cancel"),
    path("transport-receipts/<int:receipt_id>/print/", views.transport_receipt_print, name="transport_receipt_print"),
    path("orders/sales/<int:order_id>/print/", views.sales_order_print, name="sales_order_print"),
    path("orders/export-csv/", views.orders_export_csv, name="orders_export_csv"),
    path("orders/export-xlsx/", views.orders_export_xlsx, name="orders_export_xlsx"),
    path("quotations/export-csv/", views.quotations_export_csv, name="quotations_export_csv"),
    path("quotations/export-xlsx/", views.quotations_export_xlsx, name="quotations_export_xlsx"),
    path("invoices/export-csv/", views.invoices_export_csv, name="invoices_export_csv"),
    path("invoices/export-xlsx/", views.invoices_export_xlsx, name="invoices_export_xlsx"),
    path("invoices/<int:invoice_id>/export-xml/", views.invoice_export_cii_xml, name="invoice_export_cii_xml"),
    path("invoices/<int:invoice_id>/pdf/", views.invoice_pdf_download, name="invoice_pdf"),
    path("payments/export-csv/", views.payments_export_csv, name="payments_export_csv"),
    path("payments/export-xlsx/", views.payments_export_xlsx, name="payments_export_xlsx"),
    path("inventory/export-csv/", views.inventory_export_csv, name="inventory_export_csv"),
    path("inventory/export-xlsx/", views.inventory_export_xlsx, name="inventory_export_xlsx"),
    path("shared/<str:token>/", views.order_shared_view, name="order_shared_view"),
    path("pos/", views.pos_ui_view, name="pos_ui"),
    path("payments/<int:payment_id>/print/", views.payment_receipt_print, name="payment_receipt_print"),
   ]
