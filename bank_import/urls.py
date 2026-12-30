from django.urls import path

from bank_import import views

app_name = "bank_import"

urlpatterns = [
    path("upload/", views.bank_statement_import, name="import"),
    path("", views.connected_finance_dashboard_view, name="connected_dashboard"),
    path("accounts/", views.bank_accounts_list_view, name="bank_accounts_list"),
    path("accounts/<int:account_id>/map-gl/", views.bank_account_map_gl_view, name="bank_account_map_gl"),
    path("accounts/<int:account_id>/preview-attribution/", views.bank_account_attribution_preview_view, name="bank_account_attribution_preview"),
    path("connect/", views.connect_bank_wizard_view, name="connect_bank_wizard"),
    path("disconnect/<int:connection_id>/", views.disconnect_bank_view, name="disconnect_bank"),
    path("sync/<int:account_id>/", views.trigger_bank_sync_view, name="trigger_bank_sync"),
    path("reconcile/", views.bank_reconciliation_view, name="bank_reconciliation"),
    path("reconcile/<int:transaction_id>/action/", views.manual_match_transaction_view, name="manual_match_action"),
    path("brs/", views.bank_reconciliation_statement_view, name="bank_reconciliation_statement"),
    path("opening-balances/", views.bank_opening_balances_view, name="bank_opening_balances"),
    path("opening-balances/<int:record_id>/approve/", views.approve_opening_balance_view, name="approve_opening_balance"),
    path("opening-balances/<int:record_id>/reject/", views.reject_opening_balance_view, name="reject_opening_balance"),
    path("gateway-reconciliation/", views.payment_gateway_reconciliation_view, name="gateway_reconciliation"),
    path("proposed-adjustments/", views.proposed_accounting_adjustments_view, name="proposed_adjustments"),
    path("transactions/", views.consolidated_transactions_view, name="consolidated_transactions"),
    path("transactions/<int:transaction_id>/", views.bank_transaction_detail_view, name="transaction_detail"),
    path("transactions/<int:transaction_id>/lineage/", views.bank_transaction_detail_view, name="transaction_lineage"),
    path("transactions/<int:transaction_id>/360/", views.transaction_360_view, name="transaction_360"),
    path("transactions/<int:transaction_id>/gl-correction/", views.bank_transaction_gl_correction_preview_view, name="transaction_gl_correction"),
    path("mapping-center/", views.transaction_mapping_center_view, name="mapping_center"),
    path("transactions/<int:transaction_id>/edit/", views.bank_transaction_edit_view, name="transaction_edit"),
    path("transactions/<int:transaction_id>/exclude/", views.bank_transaction_exclude_view, name="transaction_exclude"),
    path("transactions/<int:transaction_id>/delete/", views.bank_transaction_delete_view, name="transaction_delete"),
    path("preview-api/", views.bank_statement_live_preview_api, name="live_preview_api"),
    path("sync-history/", views.bank_sync_history_view, name="bank_sync_history"),
    path("sync-history/<int:log_id>/", views.bank_import_batch_detail_view, name="batch_detail"),
    path("sync-all/", views.sync_all_banks_view, name="sync_all_banks"),
]
