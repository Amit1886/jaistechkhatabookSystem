from django.urls import path
from . import views
from . import erp_views

app_name = 'reports'

urlpatterns = [
    path('transactions/', views.all_transactions, name='all_transactions'),
    path('cash-book/', views.cash_book, name='cash_book'),
    path("voucher-report/", views.voucher_report, name="voucher_report"),

    path('sales/', views.sales_report, name='sales_report'),
    path('purchase/', views.purchase_report, name='purchase_report'),
    path("quotations/", views.quotation_report, name="quotation_report"),

    path('stock-summary/', views.stock_summary, name='stock_summary'),
    path('low-stock/', views.low_stock, name='low_stock'),

    path('party-ledger/', views.party_ledger, name='party_ledger'),
    path('outstanding/', views.outstanding, name='outstanding'),

    path('profit-loss/', views.profit_loss, name='profit_loss'),
    path('balance-sheet/', views.balance_sheet_view, name='balance_sheet'),
    path('day-book/', views.day_book, name='day_book'),
    path('audit-trail/', views.audit_trail, name='audit_trail'),
    path('roj-namcha/', views.roj_namcha, name='roj_namcha'),
    path('bank-book/', views.bank_book_view, name='bank_book'),
    path('receipt-report/', views.receipt_report, name='receipt_report'),

    # -----------------------------
    # ERP Accounting Reports (GL + StockLedger based)
    # -----------------------------
    path("erp/trial-balance/", erp_views.trial_balance, name="erp_trial_balance"),
    path("erp/profit-loss/", erp_views.profit_loss, name="erp_profit_loss"),
    path("erp/balance-sheet/", erp_views.balance_sheet, name="erp_balance_sheet"),
    path("erp/day-book/", erp_views.day_book, name="erp_day_book"),
    path("erp/cash-book/", erp_views.cash_book, name="erp_cash_book"),
    path("erp/bank-book/", erp_views.bank_book, name="erp_bank_book"),
    path("erp/ledger-statement/", erp_views.ledger_statement, name="erp_ledger_statement"),
    path("erp/party-outstanding/", erp_views.party_outstanding, name="erp_party_outstanding"),
    path("erp/stock/warehouse/", erp_views.warehouse_stock, name="erp_stock_warehouse"),
    path("erp/stock/product/<int:product_id>/", erp_views.product_movement, name="erp_stock_product_movement"),
    path("erp/gst/summary/", erp_views.gst_summary, name="erp_gst_summary"),

    # -----------------------------
    # Missing modules (UI wrappers)
    # -----------------------------
    path("account-summary/", views.account_summary, name="account_summary"),
    path("interest-calculation/", views.interest_calculation, name="interest_calculation"),
    path("inventory-books/", views.inventory_books, name="inventory_books"),
    path("inventory-summary/", views.inventory_summary, name="inventory_summary"),
    path("gst-report/", views.gst_report, name="gst_report"),
    path("mis-report/", views.mis_report, name="mis_report"),
    path("checklists/", views.checklist_list, name="checklist_list"),
    path("checklists/<int:checklist_id>/", views.checklist_detail, name="checklist_detail"),
    path("checklists/<int:checklist_id>/items/<int:item_id>/toggle/", views.checklist_item_toggle, name="checklist_item_toggle"),
    path("queries/", views.query_list, name="query_list"),
    path("queries/new/", views.query_create, name="query_create"),
    path("queries/<int:ticket_id>/", views.query_detail, name="query_detail"),

    # -----------------------------
    # Step 36 Retail Intelligence & Analytics
    # -----------------------------
    path("intelligence/", views.retail_intelligence_dashboard_view, name="retail_intelligence_dashboard"),
    path("retail-intelligence/", views.retail_intelligence_dashboard_view, name="retail_intelligence_alias"),
    path("intelligence/api/", views.retail_intelligence_api, name="retail_intelligence_api"),
    path("intelligence/export/<str:dimension>/", views.retail_intelligence_export_csv_view, name="retail_intelligence_export_csv"),

    # -----------------------------
    # Step 37 Business Automation & Alerts
    # -----------------------------
    path("alerts/", views.business_alerts_center_view, name="business_alerts_center"),
    path("alerts/acknowledge/<int:alert_id>/", views.acknowledge_alert_api, name="acknowledge_alert_api"),
    path("alerts/evaluate/", views.trigger_alert_evaluation_api, name="trigger_alert_evaluation_api"),

    # -----------------------------
    # Step 55 Scheduled Reconciliation & Report Delivery
    # -----------------------------
    path("scheduled-reconciliation/", views.scheduled_reconciliation_dashboard_view, name="scheduled_reconciliation_dashboard"),
    path("scheduled-reconciliation/wizard/", views.scheduled_setup_wizard_view, name="scheduled_setup_wizard"),
    path("scheduled-reconciliation/exceptions/", views.reconciliation_exception_center_view, name="reconciliation_exception_center"),
    path("scheduled-reconciliation/exceptions/<int:exception_id>/resolve/", views.reconciliation_exception_resolve_view, name="reconciliation_exception_resolve"),
    path("scheduled-reconciliation/approvals/", views.reconciliation_approval_center_view, name="reconciliation_approval_center"),
    path("scheduled-reconciliation/admin-policy/", views.admin_policy_settings_view, name="admin_policy_settings"),

    path("delivery/schedules/", views.scheduled_delivery_list_view, name="scheduled_delivery_list"),
    path("delivery/schedules/create/", views.scheduled_delivery_create_view, name="scheduled_delivery_create"),
    path("delivery/schedules/<int:schedule_id>/edit/", views.scheduled_delivery_edit_view, name="scheduled_delivery_edit"),
    path("delivery/schedules/<int:schedule_id>/toggle/", views.scheduled_delivery_toggle_view, name="scheduled_delivery_toggle"),
    path("delivery/schedules/<int:schedule_id>/delete/", views.scheduled_delivery_delete_view, name="scheduled_delivery_delete"),
    path("delivery/schedules/<int:schedule_id>/detail/", views.scheduled_delivery_detail_view, name="scheduled_delivery_detail"),
    path("delivery/schedules/<int:schedule_id>/execute/", views.scheduled_delivery_execute_now_view, name="scheduled_delivery_execute_now"),
    path("delivery/logs/", views.scheduled_delivery_logs_view, name="scheduled_delivery_logs"),
    path("delivery/catalog/", views.financial_report_catalog_view, name="financial_report_catalog"),
]
