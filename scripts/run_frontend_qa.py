import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'khatapro.settings'
django.setup()

from core.qa.frontend_runner import run_all_frontend_qa_checks

summary = run_all_frontend_qa_checks()
print(f"Frontend QA Summary: Passed {summary['passed']} / {summary['total_checks']}")
for r in summary['results']:
    print(f"  {r['check_id']}: {r['status']} (Audited: {r['total_audited']}, Passed: {r['passed_count']}, Failed: {r['failed_count']})")

