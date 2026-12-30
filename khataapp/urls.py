from django.urls import path
from . import views
from . import views_bulk
from . import views_payables

app_name = "khataapp"

urlpatterns = [
    path("party/add/", views.add_party, name="add_party"),
    path("customers/add/", views.add_customer, name="add_customer"),
    path("suppliers/add/", views.add_supplier, name="add_supplier"),
    path("party/bulk-upload/", views_bulk.party_bulk_upload, name="party_bulk_upload"),
    path("party/sample-csv/", views_bulk.party_sample_csv, name="party_sample_csv"),
    path("party/list/", views.party_list, name="party_list"),
    path('party/view/<int:party_id>/', views.party_view, name='party_view'),
    path('party/view/<int:party_id>/payment-link/', views.create_party_payment_link, name='party_payment_link'),
    path("party/edit/<int:party_id>/", views.edit_party, name="edit_party"),
    path("party/delete/<int:party_id>/", views.delete_party, name="delete_party"),
    path("credit-report/", views.credit_report_view, name="credit_report"),
    path("profile/", views.profile_view, name="profile"),
    path("profile/update-plan/", views.update_plan, name="update_plan"),
    path("my-credits/", views.my_credits, name="my_credits"),
    path("transaction/add/", views.add_transaction, name="add_transaction"),
    path("transactions/bulk-upload/", views_bulk.transaction_bulk_upload, name="transaction_bulk_upload"),
    path("transactions/sample-csv/", views_bulk.transaction_sample_csv, name="transaction_sample_csv"),
    path('transactions/', views.transaction_list, name='transaction_list'),
    path('transactions/edit/<int:id>/',views.transaction_edit,name='transaction_edit'),
    path('transactions/view/<int:id>/', views.transaction_view, name='transaction_view'),
    path("transactions/delete/<int:id>/",views.transaction_delete,name="transaction_delete"),

    # Advanced Supplier Payables, Multi-Mode Payments & History
    path("suppliers/dashboard/", views_payables.payables_dashboard, name="supplier_dashboard"),
    path("suppliers/payables/", views_payables.payables_dashboard, name="supplier_payables_dashboard"),
    path("suppliers/advances/", views_payables.supplier_advances_dashboard, name="supplier_advances_dashboard"),
    path("suppliers/advances/create/", views_payables.supplier_advance_create_view, name="supplier_advance_create"),
    path("suppliers/advances/<int:advance_id>/", views_payables.supplier_advance_detail_view, name="supplier_advance_detail"),
    path("suppliers/advances/<int:advance_id>/adjust/", views_payables.supplier_advance_adjust_view, name="supplier_advance_adjust"),
    path("suppliers/advances/<int:advance_id>/refund/", views_payables.supplier_advance_refund_view, name="supplier_advance_refund"),
    path("suppliers/advances/adjustments/<int:adjustment_id>/reverse/", views_payables.supplier_advance_adjustment_reverse_view, name="supplier_advance_adjustment_reverse"),
    path("suppliers/bills/<int:order_id>/", views_payables.supplier_bill_detail, name="supplier_bill_detail"),
    path("suppliers/payments/entry/", views_payables.payment_entry_view, name="supplier_payment_entry"),
    path("suppliers/payments/history/", views_payables.payment_history_view, name="supplier_payment_history"),
    path("suppliers/payments/<int:payment_id>/approve/", views_payables.approve_payment_view, name="supplier_payment_approve"),
    path("suppliers/payments/<int:payment_id>/reject/", views_payables.reject_payment_view, name="supplier_payment_reject"),
    path("suppliers/payments/<int:payment_id>/receipt/", views_payables.payment_receipt_view, name="supplier_payment_receipt"),
    path("suppliers/payments/<int:payment_id>/reverse/", views_payables.reverse_payment_view, name="supplier_payment_reverse"),
    path("suppliers/<int:supplier_id>/ledger/", views_payables.supplier_outstanding_ledger_view, name="supplier_outstanding_ledger"),
    path("suppliers/commitments/", views_payables.payment_commitments_view, name="supplier_commitments"),
    path("suppliers/cheques/", views_payables.cheque_clearing_desk, name="cheque_clearing_desk"),
    path("suppliers/cheques/<int:payment_id>/clear/", views_payables.clear_cheque_action, name="clear_cheque_action"),
    path("suppliers/cheques/<int:payment_id>/bounce/", views_payables.bounce_cheque_action, name="bounce_cheque_action"),
    path("suppliers/reminders/trigger/", views_payables.trigger_due_reminders, name="trigger_due_reminders"),
    path("suppliers/reports/export/", views_payables.export_supplier_reports_csv, name="export_supplier_reports"),

    # Legacy routes
    path("suppliers/<int:supplier_id>/", views.supplier_detail, name="supplier_detail"),
    path("suppliers/payments/add/", views.add_supplier_payment, name="add_supplier_payment"),

    path("agents/", views.agents_home, name="agents_home"),
    path("agents/manage/", views.field_agent_list, name="field_agent_list"),
    path("agents/create/", views.field_agent_create, name="field_agent_create"),
    path("agents/<int:agent_id>/edit/", views.field_agent_edit, name="field_agent_edit"),
    path("agents/<int:agent_id>/login-link/", views.field_agent_generate_link, name="field_agent_login_link"),
]
