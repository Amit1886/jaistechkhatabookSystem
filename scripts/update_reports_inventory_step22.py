import os

path = r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\docs\BILLENTRA_COMPLETE_REPORTS_INVENTORY.md"
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

replacements = [
    ("**JSON ONLY**", "**JSON API (PASS)**"),
    (
        "| R25 | Account Summary | Statutory / MIS | `/reports/account-summary/` | `reports:account_summary` | `views.account_summary` | `reports/modules/account_summary.html` | None | None (Missing) | Static table rows | `reports.account_summary` | **PARTIAL** (Extends `pc_universal.html`, `unified-section`) |",
        "| R25 | Account Summary | Statutory / MIS | `/reports/account-summary/` | `reports:account_summary` | `views.account_summary` | `reports/modules/account_summary.html` | None | Print, Excel, PDF | Trial Balance drill-down link | `reports.account_summary` | **PASS** |"
    ),
    (
        "| R28 | GST Report | Statutory | `/reports/gst-report/` | `reports:gst_report` | `views.gst_report` | `reports/modules/gst_report.html` | Date range (`from`, `to`) | None (Missing) | Static summaries | `reports.gst_report` | **PARTIAL** (Extends `pc_universal.html`, `unified-filter-row`) |",
        "| R28 | GST Report | Statutory | `/reports/gst-report/` | `reports:gst_report` | `views.gst_report` | `reports/modules/gst_report.html` | Date range (`from`, `to`) | Print, Excel, PDF, ERP GST JSON API | Rate summary, Invoices list | `reports.gst_report` | **PASS** |"
    ),
    (
        "| R29 | Interest Calculation | Statutory / MIS | `/reports/interest-calculation/` | `reports:interest_calculation` | `views.interest_calculation` | `reports/modules/interest_calculation.html` | None | None (Missing) | Static placeholder message | `reports.interest_calculation` | **PARTIAL** (Extends `pc_universal.html`, static placeholder) |",
        "| R29 | Interest Calculation | Statutory / MIS | `/reports/interest-calculation/` | `reports:interest_calculation` | `views.interest_calculation` | `reports/modules/interest_calculation.html` | None | Print, Excel, PDF | Party view, Party ledger drill-down links | `reports.interest_calculation` | **PASS** |"
    ),
    (
        "| R30 | MIS Report | Executive MIS | `/reports/mis-report/` | `reports:mis_report` | `views.mis_report` | `reports/modules/mis_report.html` | Date range (`from`, `to`) | None (Missing) | KPI cards (Income, Expense, Profit) | `reports.mis_report` | **PARTIAL** (Extends `pc_universal.html`, `unified-section`) |",
        "| R30 | MIS Report | Executive MIS | `/reports/mis-report/` | `reports:mis_report` | `views.mis_report` | `reports/modules/mis_report.html` | Date range (`from`, `to`) | Print, Excel, PDF | Profit & Loss link, Sales link, Day book link | `reports.mis_report` | **PASS** |"
    ),
    (
        "| R31 | Checklist List | Operations | `/reports/checklists/` | `reports:checklist_list` | `views.checklist_list` | `reports/checklist_list.html` | None | None | Link to `checklist_detail` | `system.checklist` | **PARTIAL** (Extends `pc_universal.html`, `unified-section`) |",
        "| R31 | Checklist List | Operations | `/reports/checklists/` | `reports:checklist_list` | `views.checklist_list` | `reports/checklist_list.html` | None | None | Link to `checklist_detail` | `system.checklist` | **PASS** |"
    ),
    (
        "| R32 | Checklist Detail | Operations | `/reports/checklists/<int:checklist_id>/` | `reports:checklist_detail` | `views.checklist_detail` | `reports/checklist_detail.html` | None | None | Toggle checkbox form | `system.checklist` | **PARTIAL** (Extends `pc_universal.html`, `unified-section`) |",
        "| R32 | Checklist Detail | Operations | `/reports/checklists/<int:checklist_id>/` | `reports:checklist_detail` | `views.checklist_detail` | `reports/checklist_detail.html` | None | None | Toggle checkbox action, Task form | `system.checklist` | **PASS** |"
    ),
    (
        "| R33 | Checklist Item Toggle | Operations API | `/reports/checklists/<int:checklist_id>/items/<int:item_id>/toggle/` | `reports:checklist_item_toggle` | `views.checklist_item_toggle` | *Redirects* | None | POST API | N/A | `system.checklist` | **API ACTION** |",
        "| R33 | Checklist Item Toggle | Operations API | `/reports/checklists/<int:checklist_id>/items/<int:item_id>/toggle/` | `reports:checklist_item_toggle` | `views.checklist_item_toggle` | *Redirects* | None | POST API | N/A | `system.checklist` | **API ACTION (PASS)** |"
    ),
    (
        "| R34 | Query List | Support | `/reports/queries/` | `reports:query_list` | `views.query_list` | `reports/query_list.html` | None | None | Link to `query_detail` | `system.query` | **PARTIAL** (Extends `pc_universal.html`) |",
        "| R34 | Query List | Support | `/reports/queries/` | `reports:query_list` | `views.query_list` | `reports/query_list.html` | None | None | Link to `query_detail`, Create query | `system.query` | **PASS** |"
    ),
    (
        "| R35 | Query Create | Support | `/reports/queries/new/` | `reports:query_create` | `views.query_create` | `reports/query_form.html` | None | None | Submit form | `system.query` | **PARTIAL** (Extends `pc_universal.html`, `unified-section`) |",
        "| R35 | Query Create | Support | `/reports/queries/new/` | `reports:query_create` | `views.query_create` | `reports/query_form.html` | None | None | Submit form, Cancel button | `system.query` | **PASS** |"
    ),
    (
        "| R36 | Query Detail | Support | `/reports/queries/<int:ticket_id>/` | `reports:query_detail` | `views.query_detail` | `reports/query_detail.html` | None | None | Reply form | `system.query` | **PARTIAL** (Extends `pc_universal.html`, `unified-section`) |",
        "| R36 | Query Detail | Support | `/reports/queries/<int:ticket_id>/` | `reports:query_detail` | `views.query_detail` | `reports/query_detail.html` | None | None | Update form, Back button | `system.query` | **PASS** |"
    )
]

for old, new in replacements:
    text = text.replace(old, new)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)

print("Inventory table successfully updated.")

