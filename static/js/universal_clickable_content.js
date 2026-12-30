/**
 * Billentra ERP — Universal Clickable Content & Transaction 360 Source Traceability (Step 73.37)
 * Makes every data value, date, type, credit, debit, party, status, and reference interactive.
 * Provides an accessible offcanvas drawer / modal to inspect complete financial origins.
 */
(function() {
  'use strict';

  // Inject Universal Drawer DOM container once
  function ensureDrawerElement() {
    if (document.getElementById('universalSourceDrawer')) return;

    var drawerHtml = `
      <div class="offcanvas offcanvas-end shadow-lg" tabindex="-1" id="universalSourceDrawer" aria-labelledby="universalSourceDrawerLabel" style="width: 580px; max-width: 95vw; z-index: 1080;">
        <div class="offcanvas-header bg-dark text-white py-3">
          <div>
            <h5 class="offcanvas-title fw-bold" id="universalSourceDrawerLabel">
              <i class="bi bi-shield-check text-success me-2"></i>Financial Source & Lineage Trace
            </h5>
            <div class="small text-white-50" id="universalSourceSubtitle">Inspecting transactional provenance</div>
          </div>
          <button type="button" class="btn-close btn-close-white text-reset" data-bs-dismiss="offcanvas" aria-label="Close"></button>
        </div>
        <div class="offcanvas-body p-0" id="universalSourceBody">
          <div class="text-center py-5">
            <div class="spinner-border text-primary" role="status">
              <span class="visually-hidden">Loading provenance...</span>
            </div>
            <div class="mt-2 text-muted small">Tracing ledger entries, bank statement rows, and source documents...</div>
          </div>
        </div>
        <div class="offcanvas-footer bg-light p-3 border-top d-flex justify-content-between align-items-center">
          <a href="#" id="universalSourceFull360Btn" class="btn btn-brand btn-sm">
            <i class="bi bi-search me-1"></i>Open Full Transaction 360
          </a>
          <button type="button" class="btn btn-outline-secondary btn-sm" data-bs-dismiss="offcanvas">Close</button>
        </div>
      </div>
    `;
    document.body.insertAdjacentHTML('beforeend', drawerHtml);
  }

  // Render Drawer Content from JSON
  function renderDrawerContent(data) {
    var body = document.getElementById('universalSourceBody');
    var subtitle = document.getElementById('universalSourceSubtitle');
    var fullBtn = document.getElementById('universalSourceFull360Btn');

    if (!data || data.status !== 'success') {
      body.innerHTML = `
        <div class="p-4 text-center">
          <div class="alert alert-warning border text-start">
            <div class="fw-bold mb-1"><i class="bi bi-exclamation-triangle-fill text-warning me-2"></i>Source Not Identified</div>
            <div class="small">${data && data.message ? data.message : 'SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED'}</div>
          </div>
        </div>
      `;
      return;
    }

    var idn = data.identity || {};
    var ps = data.payment_source || {};
    var ent = data.entities || {};
    var vch = data.voucher || {};
    var entries = data.journal_entries || [];

    subtitle.textContent = `${idn.transaction_number || ('#' + idn.id)} • ${idn.transaction_date || ''}`;
    if (fullBtn) {
      fullBtn.href = data.full_360_url || `/transactions/${idn.id}/360/?type=${data.ref_type}`;
    }

    // Direction & badge styling
    var isCredit = (idn.direction || '').toLowerCase() === 'credit';
    var isDebit = (idn.direction || '').toLowerCase() === 'debit';
    var dirBadge = isCredit ? '<span class="badge bg-success-subtle text-success border border-success-subtle fs-6">+CREDIT (Inflow)</span>' :
                   (isDebit ? '<span class="badge bg-danger-subtle text-danger border border-danger-subtle fs-6">-DEBIT (Outflow)</span>' :
                              '<span class="badge bg-secondary-subtle text-secondary border border-secondary-subtle fs-6">DOUBLE ENTRY</span>');

    // IDFC Warning box if flagged
    var idfcAlert = '';
    if (data.is_idfc_parser_defect && data.idfc_defect_info) {
      idfcAlert = `
        <div class="alert alert-danger border mx-3 mt-3 mb-0 small">
          <div class="fw-bold text-danger mb-1"><i class="bi bi-exclamation-octagon-fill me-1"></i>${data.idfc_defect_info.flag}</div>
          <div>${data.idfc_defect_info.warning}</div>
          <div class="mt-1 text-muted"><strong>Original Source:</strong> ${data.idfc_defect_info.original_account_in_csv} (${data.idfc_defect_info.original_filename})</div>
        </div>
      `;
    }

    // Double entry table rows
    var entryRows = '';
    if (entries && entries.length > 0) {
      entries.forEach(function(e) {
        var dr = e.debit > 0 ? `₹${Number(e.debit).toLocaleString('en-IN', {minimumFractionDigits: 2})}` : '—';
        var cr = e.credit > 0 ? `₹${Number(e.credit).toLocaleString('en-IN', {minimumFractionDigits: 2})}` : '—';
        entryRows += `
          <tr>
            <td>
              <a href="${e.account_url || '#'}" class="fw-bold text-primary text-decoration-none">${e.code}</a>
              <div class="small text-muted">${e.name}</div>
            </td>
            <td class="text-end text-danger fw-semibold">${dr}</td>
            <td class="text-end text-success fw-semibold">${cr}</td>
          </tr>
        `;
      });
    } else {
      entryRows = `<tr><td colspan="3" class="text-center text-muted py-3 fst-italic">No general ledger double-entry lines posted.</td></tr>`;
    }

    // Provenance State Badge styling
    var provState = data.provenance_state || 'RECONCILIATION PENDING';
    var provBadgeClass = 'bg-secondary';
    if (provState === 'SOURCE VERIFIED') provBadgeClass = 'bg-success';
    else if (provState === 'SOURCE PARTIALLY VERIFIED') provBadgeClass = 'bg-info text-dark';
    else if (provState === 'SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED') provBadgeClass = 'bg-danger';
    else if (provState === 'PARSER DEFECT — EVIDENCE REQUIRED') provBadgeClass = 'bg-danger';
    else if (provState === 'RECONCILIATION PENDING') provBadgeClass = 'bg-warning text-dark';

    var html = `
      ${idfcAlert}
      <div class="p-3 bg-light border-bottom">
        <div class="d-flex justify-content-between align-items-center mb-2">
          ${dirBadge}
          <div>
            <span class="badge ${provBadgeClass} border me-1">${provState}</span>
            <span class="badge ${data.reconciliation.is_matched ? 'bg-success' : 'bg-warning text-dark'}">${(idn.status || 'UNRECONCILED').toUpperCase()}</span>
          </div>
        </div>
        <div class="h3 fw-bold mb-1 ${isCredit ? 'text-success' : (isDebit ? 'text-danger' : 'text-dark')}">
          ${isCredit ? '+' : (isDebit ? '-' : '')}₹${Number(idn.amount || 0).toLocaleString('en-IN', {minimumFractionDigits: 2})}
        </div>
        <div class="small fw-semibold text-dark">${data.source_headline || ''}</div>
      </div>

      <div class="p-3">
        <!-- Master Lineage Summary -->
        <h6 class="fw-bold text-dark mb-2"><i class="bi bi-diagram-3-fill text-primary me-2"></i>Source Lineage & Origin</h6>
        <div class="table-responsive border rounded mb-3">
          <table class="table table-sm table-striped mb-0 small">
            <tbody>
              <tr><td class="text-muted" style="width: 38%;">Source Module:</td><td class="fw-semibold">${idn.source_module || 'N/A'}</td></tr>
              <tr><td class="text-muted">Payment Rail / Mode:</td><td class="fw-bold text-primary font-monospace">${(ps.mode || 'N/A').toUpperCase()}</td></tr>
              <tr><td class="text-muted">External / UTR Ref:</td><td class="font-monospace fw-bold text-dark">${idn.reference_number || idn.external_reference || 'N/A'}</td></tr>
              <tr><td class="text-muted">Liquid Account:</td><td><a href="${ps.account_url || '#'}" class="fw-bold text-decoration-none text-primary">${ps.account_name || 'N/A'}</a></td></tr>
              <tr><td class="text-muted">Counterparty / Party:</td><td class="fw-semibold">${ent.party ? `<a href="${ent.party.url}" class="text-decoration-none">${ent.party.name} (${ent.party.type})</a>` : (ps.counterparty || 'Not Allocated')}</td></tr>
              <tr><td class="text-muted">Accounting Voucher:</td><td>${vch.url ? `<a href="${vch.url}" class="fw-bold text-decoration-none text-success">${vch.id}</a>` : `<span class="badge bg-warning-subtle text-warning border">${vch.status || 'NO VOUCHER'}</span>`}</td></tr>
              <tr><td class="text-muted">Posting Date:</td><td>${idn.posting_date || idn.transaction_date || 'N/A'}</td></tr>
              <tr><td class="text-muted">Created / Approved By:</td><td>${idn.created_by || 'System'} • ${idn.approved_by || 'Pending Review'}</td></tr>
            </tbody>
          </table>
        </div>

        <!-- Narration Box -->
        <div class="mb-3">
          <label class="form-label fw-bold text-dark small mb-1">Narration / Description</label>
          <div class="p-2 bg-light border rounded font-monospace small text-dark">${idn.description || 'No description recorded.'}</div>
        </div>

        <!-- Associated GL Entries -->
        <h6 class="fw-bold text-dark mb-2"><i class="bi bi-journal-text text-success me-2"></i>General Ledger Double-Entry Postings</h6>
        <div class="table-responsive border rounded mb-3">
          <table class="table table-sm table-bordered mb-0 small">
            <thead class="table-light">
              <tr>
                <th>Account Code & Name</th>
                <th class="text-end" style="width: 25%;">Debit</th>
                <th class="text-end" style="width: 25%;">Credit</th>
              </tr>
            </thead>
            <tbody>
              ${entryRows}
            </tbody>
          </table>
        </div>
      </div>
    `;

    body.innerHTML = html;
  }

  // Open Drawer and Fetch Source Explanation
  function openSourceExplanation(refType, refId) {
    ensureDrawerElement();
    var drawerEl = document.getElementById('universalSourceDrawer');
    if (typeof bootstrap !== 'undefined' && bootstrap.Offcanvas) {
      var offcanvas = bootstrap.Offcanvas.getOrCreateInstance(drawerEl);
      offcanvas.show();
    } else {
      drawerEl.classList.add('show');
      drawerEl.style.visibility = 'visible';
      drawerEl.style.transform = 'none';
      drawerEl.style.display = 'block';
    }

    var closeBtn = drawerEl.querySelector('.btn-close');
    if (closeBtn) {
      closeBtn.onclick = function() {
        if (typeof bootstrap !== 'undefined' && bootstrap.Offcanvas) {
          bootstrap.Offcanvas.getOrCreateInstance(drawerEl).hide();
        } else {
          drawerEl.classList.remove('show');
          drawerEl.style.visibility = 'hidden';
          drawerEl.style.display = 'none';
        }
      };
    }
    var body = document.getElementById('universalSourceBody');
    body.innerHTML = `
      <div class="text-center py-5">
        <div class="spinner-border text-primary" role="status">
          <span class="visually-hidden">Loading provenance...</span>
        </div>
        <div class="mt-2 text-muted small">Tracing ledger entries, bank statement rows, and source documents...</div>
      </div>
    `;

    // Fetch JSON from API
    fetch(`/api/transactions/${encodeURIComponent(refType)}/${encodeURIComponent(refId)}/source-explanation/`)
      .then(function(resp) {
        if (!resp.ok) {
          return resp.json().then(function(errData) {
            throw new Error(errData.message || ('Server returned HTTP ' + resp.status));
          });
        }
        return resp.json();
      })
      .then(function(data) {
        renderDrawerContent(data);
      })
      .catch(function(err) {
        body.innerHTML = `
          <div class="p-4 text-center">
            <div class="alert alert-danger border text-start">
              <div class="fw-bold mb-1"><i class="bi bi-x-circle-fill text-danger me-2"></i>Investigation Required</div>
              <div class="small">${err.message || 'Failed to resolve transaction provenance.'}</div>
              <div class="mt-2 small text-muted">SOURCE NOT IDENTIFIED — INVESTIGATION REQUIRED</div>
            </div>
          </div>
        `;
      });
  }

  // Global Event Delegation for Interactive Elements
  document.addEventListener('click', function(e) {
    // 0. Check if user clicked a direct navigation entity badge/link [data-href] or .clickable-entity-link
    var entityBtn = e.target.closest('[data-href], .clickable-entity-link');
    if (entityBtn && !e.target.closest('button, input, select, textarea, .btn, .dropdown-menu')) {
      var href = entityBtn.getAttribute('data-href') || entityBtn.getAttribute('href');
      if (href && href !== '#' && !href.startsWith('javascript:')) {
        e.preventDefault();
        window.location.href = href;
        return;
      }
    }

    // 1. Check if user clicked a .clickable-source-btn or element with data-ref-id
    var sourceBtn = e.target.closest('.clickable-source-btn, [data-ref-id]');
    if (sourceBtn) {
      var refId = sourceBtn.getAttribute('data-ref-id');
      var refType = sourceBtn.getAttribute('data-ref-type') || 'bank_transaction';

      // If it's explicitly a source button or credit/debit cell, open drawer
      if (sourceBtn.classList.contains('clickable-source-btn') || sourceBtn.classList.contains('clickable-direction-cell')) {
        e.preventDefault();
        openSourceExplanation(refType, refId);
        return;
      }
    }
  });

  // Expose API globally
  window.BillentraClickable = {
    openSourceExplanation: openSourceExplanation,
    ensureDrawerElement: ensureDrawerElement
  };

  // Auto-init drawer on DOM ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', ensureDrawerElement);
  } else {
    ensureDrawerElement();
  }
})();
