import os, sys
from pathlib import Path

with open('accounts/templates/accounts/dashboard.html', 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

p_start = text.find('<!-- STEP 5 & ROADMAP STEPS 1-5: INVENTORY HEALTH & SMART REORDER HUB -->')
p_end = text.find('<!-- Real-Time Background Refresh Script (20s cycle) -->')
cluster = text[p_start:p_end]

# Design the consolidated container
wrapper_header = """<!-- ============================================================== -->
<!-- CONSOLIDATED PROCUREMENT, SUPPLIER & INVENTORY OPERATIONS HUB  -->
<!-- (Steps 1–10: Reorder, Replenish, Rates, Requisitions, POs & GRN)-->
<!-- ============================================================== -->
<div class="smart-card smart-card-wide" id="procurement-supplier-master-hub" style="margin-top: 16px; border: 1px solid #cbd5e1; border-radius: 12px; background: #ffffff; box-shadow: 0 4px 12px rgba(0,0,0,0.03);">
  <div class="smart-card-header" style="justify-content: space-between; align-items: center; border-bottom: 1px solid #e2e8f0; padding: 14px 18px; display: flex; flex-wrap: wrap; gap: 10px;">
    <div>
      <div class="d-flex align-items-center gap-2">
        <span style="font-size: 22px;">🏢</span>
        <h3 style="margin: 0; font-size: 17px; font-weight: 700; color: #0f172a;">Supplier &amp; Procurement Operations Command Center</h3>
        <span class="badge" style="background:#e0f2fe; color:#0284c7; font-size:11px; font-weight:600; padding:3px 8px; border-radius:999px;">Steps 1–10 Integrated</span>
        <span id="reorderLiveStatusBadge" class="badge" style="background:#dcfce7; color:#15803d; font-size:11px; font-weight:600; padding:3px 8px; border-radius:999px;">
          <i class="bi bi-broadcast me-1"></i> Live Active
        </span>
      </div>
      <p class="muted-text mb-0" style="font-size: 12px; color: #64748b; margin-top: 2px;">
        Unified management for supplier master, smart reorders, algorithmic replenishment, rate comparison, PR approvals, purchase orders, and QA goods receipts.
        <span id="reorderLastSync" style="font-weight:600; color:#475569; margin-left:6px;">Updated just now</span>
      </p>
    </div>
    <div class="d-flex align-items-center gap-2 flex-wrap">
      <a href="{% url 'procurement:supplier_list' %}" class="btn btn-sm btn-outline-primary" style="font-size:12px; font-weight:600; padding:4px 10px;">
        <i class="bi bi-truck me-1"></i> Supplier Directory
      </a>
      <a href="{% url 'procurement:po_list' %}" class="btn btn-sm btn-outline-dark" style="font-size:12px; font-weight:600; padding:4px 10px;">
        <i class="bi bi-cart-check me-1"></i> Orders
      </a>
      <a href="{% url 'procurement:grn_create' %}" class="btn btn-sm btn-primary" style="font-size:12px; font-weight:600; padding:4px 12px;">
        <i class="bi bi-box-arrow-in-down me-1"></i> + Receive GRN
      </a>
      <button class="btn btn-sm btn-light border" type="button" onclick="toggleProcurementHubDetails(this)" style="font-size:12px; font-weight:600; padding:4px 10px;">
        <i class="bi bi-chevron-up" id="procurementHubToggleIcon"></i> <span id="procurementHubToggleLabel">Compact View</span>
      </button>
    </div>
  </div>

  <!-- Operational Flow Bar (Steps 3 -> 10) -->
  <div style="background: #f8fafc; border-bottom: 1px solid #e2e8f0; padding: 10px 18px;">
    <div class="d-flex align-items-center justify-content-between flex-wrap gap-2 text-muted" style="font-size: 11px;">
      <span class="fw-semibold text-dark"><i class="bi bi-diagram-3 me-1 text-primary"></i> Procurement Lifecycle:</span>
      <span class="badge bg-white text-dark border">1. Supplier Master</span>
      <i class="bi bi-arrow-right text-muted"></i>
      <span class="badge bg-white text-dark border">2. Product Mapping</span>
      <i class="bi bi-arrow-right text-muted"></i>
      <span class="badge bg-white text-dark border">3. Reorder &amp; Replenish</span>
      <i class="bi bi-arrow-right text-muted"></i>
      <span class="badge bg-white text-dark border">4. Rate Comparison</span>
      <i class="bi bi-arrow-right text-muted"></i>
      <span class="badge bg-white text-dark border">5. Requisition Approval</span>
      <i class="bi bi-arrow-right text-muted"></i>
      <span class="badge bg-white text-dark border">6. Purchase Order</span>
      <i class="bi bi-arrow-right text-muted"></i>
      <span class="badge bg-white text-dark border">7. GRN &amp; QC Inspection</span>
      <i class="bi bi-arrow-right text-muted"></i>
      <span class="badge bg-success-subtle text-success border border-success-subtle fw-bold">8. Stock Posted</span>
    </div>
  </div>

  <!-- Sub-Tabs Navigation -->
  <div style="border-bottom: 1px solid #e2e8f0; background: #ffffff; padding: 0 18px;">
    <ul class="nav nav-tabs border-0" id="procurementHubTabs" role="tablist" style="gap: 4px; margin-bottom: -1px;">
      <li class="nav-item" role="presentation">
        <button class="nav-link active fw-bold text-dark border-bottom-0 py-2 px-3" id="tab-proc-overview" type="button" onclick="switchProcurementTab('overview')" style="font-size: 12px; border-radius: 6px 6px 0 0;">
          📊 Overview Scorecard
        </button>
      </li>
      <li class="nav-item" role="presentation">
        <button class="nav-link text-muted border-bottom-0 py-2 px-3" id="tab-proc-reorder" type="button" onclick="switchProcurementTab('reorder')" style="font-size: 12px; border-radius: 6px 6px 0 0;">
          📦 Stock Reorder &amp; Proposals (Steps 5–6)
        </button>
      </li>
      <li class="nav-item" role="presentation">
        <button class="nav-link text-muted border-bottom-0 py-2 px-3" id="tab-proc-quotes" type="button" onclick="switchProcurementTab('quotes')" style="font-size: 12px; border-radius: 6px 6px 0 0;">
          ⚖️ Rate Comparison &amp; Requisitions (Steps 7–8)
        </button>
      </li>
      <li class="nav-item" role="presentation">
        <button class="nav-link text-muted border-bottom-0 py-2 px-3" id="tab-proc-orders" type="button" onclick="switchProcurementTab('orders')" style="font-size: 12px; border-radius: 6px 6px 0 0;">
          🚚 Orders &amp; Goods Receipts (Steps 9–10)
        </button>
      </li>
    </ul>
  </div>

  <!-- Collapsible Details Wrapper containing all 6 preserved sub-cards -->
  <div id="procurementHubDetailsWrapper" style="padding: 16px 18px;">
"""

wrapper_footer = """
  </div>
</div>

<script>
  function switchProcurementTab(tabName) {
    var tabs = ['overview', 'reorder', 'quotes', 'orders'];
    tabs.forEach(function(t) {
      var btn = document.getElementById('tab-proc-' + t);
      if (btn) {
        if (t === tabName) {
          btn.classList.add('active', 'fw-bold', 'text-dark');
          btn.classList.remove('text-muted');
        } else {
          btn.classList.remove('active', 'fw-bold', 'text-dark');
          btn.classList.add('text-muted');
        }
      }
    });

    var cReorder = document.getElementById('inventory-smart-reorder-hub');
    var cProcAction = document.getElementById('procurement-action-row');
    var cReplenish = document.getElementById('realtime-replenishment-center');
    var cRates = document.getElementById('supplier-rate-intelligence-center');
    var cRequis = document.getElementById('purchase-requisition-approval-center');
    var cOrders = document.getElementById('purchase-order-supplier-center');
    var cGrn = document.getElementById('goods-receipt-qc-center');

    if (tabName === 'overview') {
      if (cReorder) cReorder.style.display = 'block';
      if (cProcAction) cProcAction.style.display = 'flex';
      if (cReplenish) cReplenish.style.display = 'none';
      if (cRates) cRates.style.display = 'none';
      if (cRequis) cRequis.style.display = 'none';
      if (cOrders) cOrders.style.display = 'none';
      if (cGrn) cGrn.style.display = 'none';
    } else if (tabName === 'reorder') {
      if (cReorder) cReorder.style.display = 'block';
      if (cProcAction) cProcAction.style.display = 'flex';
      if (cReplenish) cReplenish.style.display = 'block';
      if (cRates) cRates.style.display = 'none';
      if (cRequis) cRequis.style.display = 'none';
      if (cOrders) cOrders.style.display = 'none';
      if (cGrn) cGrn.style.display = 'none';
    } else if (tabName === 'quotes') {
      if (cReorder) cReorder.style.display = 'none';
      if (cProcAction) cProcAction.style.display = 'none';
      if (cReplenish) cReplenish.style.display = 'none';
      if (cRates) cRates.style.display = 'block';
      if (cRequis) cRequis.style.display = 'block';
      if (cOrders) cOrders.style.display = 'none';
      if (cGrn) cGrn.style.display = 'none';
    } else if (tabName === 'orders') {
      if (cReorder) cReorder.style.display = 'none';
      if (cProcAction) cProcAction.style.display = 'none';
      if (cReplenish) cReplenish.style.display = 'none';
      if (cRates) cRates.style.display = 'none';
      if (cRequis) cRequis.style.display = 'none';
      if (cOrders) cOrders.style.display = 'block';
      if (cGrn) cGrn.style.display = 'block';
    }
  }

  function toggleProcurementHubDetails(btn) {
    var wrapper = document.getElementById('procurementHubDetailsWrapper');
    var icon = document.getElementById('procurementHubToggleIcon');
    var label = document.getElementById('procurementHubToggleLabel');
    if (!wrapper) return;
    if (wrapper.style.display === 'none') {
      wrapper.style.display = 'block';
      if (icon) icon.className = 'bi bi-chevron-up';
      if (label) label.textContent = 'Compact View';
    } else {
      wrapper.style.display = 'none';
      if (icon) icon.className = 'bi bi-chevron-down';
      if (label) label.textContent = 'Expand Details';
    }
  }

  // Initialize overview tab on load
  document.addEventListener('DOMContentLoaded', function() {
    switchProcurementTab('overview');
  });
</script>
"""

# In the cluster, give the procurement action row an id so it can be toggled:
# replace '<div class="row g-3" style="margin-top: 4px;">' with '<div class="row g-3" id="procurement-action-row" style="margin-top: 4px;">'
cluster_modified = cluster.replace('<div class="row g-3" style="margin-top: 4px;">', '<div class="row g-3" id="procurement-action-row" style="margin-top: 4px;">', 1)

new_cluster = wrapper_header + cluster_modified + wrapper_footer

new_dashboard_text = text[:p_start] + new_cluster + text[p_end:]

with open('accounts/templates/accounts/dashboard.html', 'w', encoding='utf-8') as f:
    f.write(new_dashboard_text)

print("SUCCESS: accounts/templates/accounts/dashboard.html updated with consolidated procurement hub.")
