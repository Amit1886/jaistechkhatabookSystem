with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

p_start = text.find('<!-- STEP 5 & ROADMAP STEPS 1-5: INVENTORY HEALTH & SMART REORDER HUB -->')
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')
cluster = text[p_start:p_end]

# Inspect c2 end
off_c2 = cluster.find('id="realtime-replenishment-center"')
off_c3 = cluster.find('id="supplier-rate-intelligence-center"')
print("Between c2 and c3:")
print(repr(cluster[off_c3-150:off_c3]))

# Inspect c5 end
off_c5 = cluster.find('id="purchase-order-supplier-center"')
off_c6 = cluster.find('id="goods-receipt-qc-center"')
print("\nBetween c5 and c6:")
print(repr(cluster[off_c6-150:off_c6]))

# Inspect c6 end
print("\nEnd of c6:")
print(repr(cluster[-150:]))
