with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

p_start = text.find('<!-- STEP 5 & ROADMAP STEPS 1-5: INVENTORY HEALTH & SMART REORDER HUB -->')
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')
cluster = text[p_start:p_end]

offsets = [
    ('c1', cluster.find('id="inventory-smart-reorder-hub"')),
    ('c2', cluster.find('id="realtime-replenishment-center"')),
    ('c3', cluster.find('id="supplier-rate-intelligence-center"')),
    ('c4', cluster.find('id="purchase-requisition-approval-center"')),
    ('c5', cluster.find('id="purchase-order-supplier-center"')),
    ('c6', cluster.find('id="goods-receipt-qc-center"')),
]
print(offsets)

for i in range(len(offsets)):
    name, off = offsets[i]
    next_off = offsets[i+1][1] if i+1 < len(offsets) else len(cluster)
    chunk = cluster[off:next_off]
    print(f"{name}: length={len(chunk)}, open={chunk.count('<div')}, close={chunk.count('</div')}")
