# TASK 24873-R13 — Regression Tests

- Command (`task-30714`):
  `.\.venv\Scripts\python.exe manage.py test commerce.tests_purchase_return_24873_r12 commerce.tests_sales_return_24873_r11 commerce.tests_credit_note_24873_r9 commerce.tests_debit_note_24873_r10 commerce.tests_share_24824 commerce.tests_exports_24829 --settings=khatapro.test_settings --keepdb --verbosity 2`
- Result: **20/20 passed** in `97.676s` (`OK`, exit code `0`) on isolated test DB `django-test-20108.sqlite3`.
- `manage.py check --settings=khatapro.test_settings`: `System check identified no issues (0 silenced).`
- `manage.py makemigrations --check --dry-run --settings=khatapro.test_settings`: `No changes detected`.
