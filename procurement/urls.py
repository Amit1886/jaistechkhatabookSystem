from django.urls import path

from procurement import views
from procurement import views_rfq_workflow
from procurement import views_grn_workflow
from procurement import views_reorder
from procurement import views_replenishment
from procurement import views_rate_comparison
from procurement import views_purchase_requisition
from procurement import views_purchase_orders


app_name = "procurement"

urlpatterns = [
    # Admin/User supplier management (tenant-scoped)
    path("suppliers/", views.supplier_list, name="supplier_list"),
    path("suppliers/add/", views.supplier_add, name="supplier_add"),
    path("suppliers/<int:supplier_id>/edit/", views.supplier_edit, name="supplier_edit"),
    path("suppliers/<int:supplier_id>/delete/", views.supplier_delete, name="supplier_delete"),

    # Mapping + upload
    path("supplier-products/", views.supplier_product_mapping, name="supplier_product_mapping"),

    # User comparison
    path("compare/", views.supplier_price_comparison, name="supplier_price_comparison"),

    # Step 9: Purchase Order & Supplier Portal
    path("orders/", views_purchase_orders.po_list, name="po_list"),
    path("orders/<int:po_id>/", views_purchase_orders.po_detail, name="po_detail"),
    path("orders/create-from-requisition/<int:requisition_id>/", views_purchase_orders.po_create_from_requisition, name="po_create_from_requisition"),
    path("orders/<int:po_id>/clarification/", views_purchase_orders.po_buyer_clarification, name="po_buyer_clarification"),
    path("orders/<int:po_id>/approval-act/", views_purchase_orders.po_internal_approval_act, name="po_internal_approval_act"),

    # Step 8: Purchase Requisition & Multi-Level Approval
    path("requisitions/", views_purchase_requisition.requisition_list, name="requisition_list"),
    path("requisitions/create/", views_purchase_requisition.requisition_create, name="requisition_create"),
    path("requisitions/<int:requisition_id>/", views_purchase_requisition.requisition_detail, name="requisition_detail"),
    path("requisitions/<int:requisition_id>/submit/", views_purchase_requisition.requisition_submit, name="requisition_submit"),
    path("requisitions/<int:requisition_id>/act/", views_purchase_requisition.requisition_act_approval, name="requisition_act_approval"),
    path("requisitions/<int:requisition_id>/cancel/", views_purchase_requisition.requisition_cancel, name="requisition_cancel"),
    path("requisitions/inbox/", views_purchase_requisition.approval_inbox, name="requisition_approval_inbox"),
    path("requisitions/api/metrics/", views_purchase_requisition.api_dashboard_requisition_metrics, name="api_requisition_metrics"),

    # Step 7: Multi-Supplier Rate Comparison Engine
    path("compare-rates/", views_rate_comparison.rate_comparison_workspace, name="rate_comparison_workspace"),
    path("compare-rates/product/<int:product_id>/", views_rate_comparison.rate_comparison_for_product, name="rate_comparison_for_product"),
    path("compare-rates/api/", views_rate_comparison.api_compare_rates, name="api_compare_rates"),
    path("compare-rates/snapshots/<str:snapshot_code>/", views_rate_comparison.snapshot_detail, name="snapshot_detail"),

    # Step 4: RFQ, Quotations, Comparison & Approvals
    path("rfq/", views_rfq_workflow.rfq_list, name="rfq_list"),
    path("rfq/create/", views_rfq_workflow.rfq_create, name="rfq_create"),
    path("rfq/<int:rfq_id>/", views_rfq_workflow.rfq_detail, name="rfq_detail"),
    path("rfq/<int:rfq_id>/quote/", views_rfq_workflow.quotation_entry, name="quotation_entry"),
    path("rfq/<int:rfq_id>/compare/", views_rfq_workflow.quotation_comparison, name="rfq_comparison"),
    path("rfq/<int:rfq_id>/submit-approval/", views_rfq_workflow.submit_quote_approval, name="submit_quote_approval"),
    path("approvals/", views_rfq_workflow.approval_queue, name="approval_queue"),
    path("approvals/<int:approval_id>/act/", views_rfq_workflow.act_approval, name="act_approval"),
    path("quotes/<int:quotation_id>/convert-po/", views_rfq_workflow.convert_to_po, name="convert_to_po"),

    # Step 5: Goods Receipt Note (GRN), Batch/Lot & Three-Way Matching
    path("grn/", views_grn_workflow.grn_list, name="grn_list"),
    path("grn/create/", views_grn_workflow.grn_create, name="grn_create"),
    path("grn/<int:grn_id>/", views_grn_workflow.grn_detail, name="grn_detail"),
    path("grn/<int:grn_id>/inspect/", views_grn_workflow.grn_inspection, name="grn_inspection"),
    path("grn/<int:grn_id>/accept/", views_grn_workflow.grn_accept, name="grn_accept"),
    path("batches/", views_grn_workflow.batch_list, name="batch_list"),
    path("batches/<int:batch_id>/", views_grn_workflow.batch_detail, name="batch_detail"),
    path("matching/", views_grn_workflow.three_way_match_dashboard, name="three_way_match_dashboard"),
    path("matching/perform/", views_grn_workflow.perform_three_way_match, name="perform_three_way_match"),
    path("matching/<int:match_id>/", views_grn_workflow.match_detail, name="match_detail"),
    path("matching/<int:match_id>/resolve/", views_grn_workflow.resolve_match_exception, name="resolve_match_exception"),
    path("matching/<int:match_id>/post-financials/", views_grn_workflow.post_match_financials, name="post_match_financials"),
    path("matching/exceptions/", views_grn_workflow.exception_queue, name="exception_queue"),
    path("matching/posting-history/", views_grn_workflow.posting_history, name="posting_history"),

    # Step 5 (Roadmap Step 5): Smart Stock Reorder Rules & Replenishment Calculation Engine
    path("reorder/", views_reorder.reorder_dashboard, name="reorder_dashboard"),
    path("reorder/rules/", views_reorder.reorder_rules_list, name="reorder_rules_list"),
    path("reorder/rules/create/", views_reorder.reorder_rule_create, name="reorder_rule_create"),
    path("reorder/rules/<int:rule_id>/edit/", views_reorder.reorder_rule_edit, name="reorder_rule_edit"),
    path("reorder/rules/<int:rule_id>/toggle/", views_reorder.reorder_rule_toggle, name="reorder_rule_toggle"),
    path("reorder/calc/<int:product_id>/", views_reorder.reorder_calculation_detail, name="reorder_calculation_detail"),
    path("reorder/exceptions/", views_reorder.reorder_exception_dashboard, name="reorder_exception_dashboard"),
    path("reorder/api/preview/", views_reorder.api_reorder_preview, name="api_reorder_preview"),

    # Step 6 (Roadmap Step 6): Real-Time Replenishment Engine & Proposals
    path("replenishment/", views_replenishment.replenishment_center, name="replenishment_center"),
    path("replenishment/proposals/<int:proposal_id>/", views_replenishment.proposal_detail, name="proposal_detail"),
    path("replenishment/proposals/<int:proposal_id>/status/", views_replenishment.proposal_update_status, name="proposal_update_status"),
    path("replenishment/evaluate-now/", views_replenishment.trigger_realtime_evaluation, name="trigger_realtime_evaluation"),

    # Alerts
    path("alerts/<int:alert_id>/read/", views.mark_alert_read, name="mark_alert_read"),

    # Helpers
    path("api/low-stock-best/", views.api_low_stock_best_suppliers, name="api_low_stock_best"),
    path("api/send-whatsapp-order/", views.api_send_whatsapp_order, name="api_send_whatsapp_order"),
    path("purchase-orders/<int:po_id>/print/", views.purchase_order_print, name="purchase_order_print"),
]

