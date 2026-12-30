# TASK 24873-R2 — Migration Verification
- **Command**: `manage.py makemigrations --check --dry-run --settings=khatapro.test_settings` (`task-30316`)
- **Status**: **BLOCKED** (exit code `1`).
- **Finding**: `commerce/models.py` is missing `DeliveryChallan`, `DeliveryChallanItem`, `TransportReceipt`, `CustomerProductPrice`, `ProductPriceHistory`, and fields from migrations `0027`–`0033` that were lost during the earlier `git checkout -- commerce/models.py`.
