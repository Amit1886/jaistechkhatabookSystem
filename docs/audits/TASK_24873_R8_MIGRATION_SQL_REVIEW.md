# TASK 24873-R8 — Migration SQL Review

## 1. Command Executed
```powershell
.\.venv\Scripts\python.exe manage.py sqlmigrate commerce 0035 --settings=khatapro.test_settings
```

## 2. Tables Created
- `commerce_creditnote` (`id`, `number`, `amount`, `tax_amount`, `reason`, `status`, `created_at`, `invoice_id` -> `commerce_invoice(id)`, `owner_id` -> `accounts_user(id)`, `party_id` -> `khataapp_party(id)`)
- `commerce_debitnote` (`id`, `number`, `amount`, `tax_amount`, `reason`, `status`, `created_at`, `order_id` -> `commerce_order(id)`, `owner_id` -> `accounts_user(id)`, `party_id` -> `khataapp_party(id)`)
- `commerce_purchasereturn` (`id`, `qty`, `amount`, `reason`, `status`, `created_at`, `order_id` -> `commerce_order(id)`, `owner_id` -> `accounts_user(id)`, `party_id` -> `khataapp_party(id)`, `product_id` -> `commerce_product(id)`)
- `commerce_salesreturn` (`id`, `qty`, `amount`, `reason`, `status`, `created_at`, `invoice_id` -> `commerce_invoice(id)`, `owner_id` -> `accounts_user(id)`, `party_id` -> `khataapp_party(id)`, `product_id` -> `commerce_product(id)`)

## 3. Indexes Created
- `commerce_creditnote`: `number`, `status`, `invoice_id`, `owner_id`, `party_id`
- `commerce_debitnote`: `number`, `status`, `order_id`, `owner_id`, `party_id`
- `commerce_purchasereturn`: `status`, `order_id`, `owner_id`, `party_id`, `product_id`
- `commerce_salesreturn`: `status`, `invoice_id`, `owner_id`, `party_id`, `product_id`

## 4. Assessment
- Only `CREATE TABLE` and `CREATE INDEX` statements for the 4 new models were generated.
- No destructive `DROP`, `ALTER`, or historical table modifications were emitted.
