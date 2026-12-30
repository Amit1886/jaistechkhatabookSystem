"""
Fix marketing/tests_provider_sync.py:
1. Campaign.Status.ACTIVE -> Campaign.Status.RUNNING  (ACTIVE does not exist)
2. _make_integration for google -> set credential_reference="GOOGLE_ADS"
   so env var prefix matches GOOGLE_ADS_CLIENT_ID etc. that tests patch.
"""
import pathlib, sys

path = pathlib.Path(r"C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem\marketing\tests_provider_sync.py")
src = path.read_text(encoding="utf-8")
original = src

# --- Fix 1: Campaign.Status.ACTIVE -> Campaign.Status.RUNNING ---
count_active = src.count('"status": Campaign.Status.ACTIVE,')
src = src.replace(
    '"status": Campaign.Status.ACTIVE,',
    '"status": Campaign.Status.RUNNING,'
)
print(f"Fix1: Campaign.Status.ACTIVE replaced: {count_active} occurrences")

# --- Fix 2: credential_reference inline fix ---
old_cred = '"credential_reference": platform.upper(),'
new_cred = '"credential_reference": "GOOGLE_ADS" if platform in ("google", "google_ads", "youtube") else platform.upper(),'

count_cred = src.count(old_cred)
if count_cred > 0:
    src = src.replace(old_cred, new_cred)
    print(f"Fix2: credential_reference inline fixed: {count_cred} occurrences")
else:
    print("Fix2: inline pattern not found - checking block replacement")
    old_block = (
        'def _make_integration(company, platform="meta", status="connected", meta=None):\n'
        '    conn, _ = IntegrationConnection.objects.update_or_create(\n'
        '        company=company,\n'
        '        platform=platform,\n'
        '        defaults={\n'
        '            "status": status,\n'
        '            "credential_reference": platform.upper(),\n'
        '            "metadata": meta or {"ad_account_id": "123456789"},\n'
        '        },\n'
        '    )\n'
        '    return conn'
    )
    new_block = (
        'def _make_integration(company, platform="meta", status="connected", meta=None):\n'
        '    # Google Ads credentials use the "GOOGLE_ADS" prefix (not just "GOOGLE")\n'
        '    cred_ref = "GOOGLE_ADS" if platform in ("google", "google_ads", "youtube") else platform.upper()\n'
        '    conn, _ = IntegrationConnection.objects.update_or_create(\n'
        '        company=company,\n'
        '        platform=platform,\n'
        '        defaults={\n'
        '            "status": status,\n'
        '            "credential_reference": cred_ref,\n'
        '            "metadata": meta or {"ad_account_id": "123456789"},\n'
        '        },\n'
        '    )\n'
        '    return conn'
    )
    if old_block in src:
        src = src.replace(old_block, new_block)
        print("Fix2: block replacement done")
    else:
        print("Fix2: FAILED - could not find pattern")

if src != original:
    path.write_text(src, encoding="utf-8")
    print("File written successfully")
else:
    print("WARNING: No changes made")

print("Done.")
