with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

p_start = text.find('<!-- STEP 5 & ROADMAP STEPS 1-5: INVENTORY HEALTH & SMART REORDER HUB -->')
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')
cluster = text[p_start:p_end]

tags = ['inventory-smart-reorder-hub', 'realtime-replenishment-center', 'supplier-rate-intelligence-center', 'purchase-requisition-approval-center', 'purchase-order-supplier-center', 'goods-receipt-qc-center']
for t in tags:
    pos = cluster.find(t)
    print(f"{t}: found at offset {pos}")
