/**
 * Billentra ERP — Universal Omni-Search & Ctrl+K Modal Controller (Step 2)
 * 
 * Features:
 * - Ctrl+K / Cmd+K global keyboard shortcut.
 * - Auto-mounting modal UI with backdrop blur and responsive layout.
 * - Multi-entity grouped results: Products, Parties, Documents, Financial/Payments, Accounting.
 * - Smart clickable pills & context chips linking to source provenance drawer (#universalSourceDrawer)
 *   and full details.
 * - Arrow key navigation (Up/Down) & Enter selection.
 * - Debounced input handling (250ms) with fetch cancellation via AbortController.
 * - Highlighting of search terms and clean empty/loading states.
 */
(function() {
  'use strict';

  var searchModal = null;
  var searchInput = null;
  var searchResults = null;
  var abortController = null;
  var activeIndex = -1;
  var debounceTimer = null;

  function ensureSearchModal() {
    if (document.getElementById('omniSearchModal')) return;

    var modalHtml = `
      <div class="omni-search-backdrop" id="omniSearchBackdrop" style="display: none;">
        <div class="omni-search-modal" id="omniSearchModal" role="dialog" aria-modal="true" aria-labelledby="omniSearchInput">
          <!-- Search Header -->
          <div class="omni-search-header">
            <i class="bi bi-search omni-search-icon"></i>
            <input type="text" id="omniSearchInput" class="omni-search-input" placeholder="Search invoices, parties, items, ledger, payments, SKUs... (Ctrl+K)" autocomplete="off" spellcheck="false">
            <span class="omni-search-kbd">ESC</span>
          </div>

          <!-- Quick Filters Bar -->
          <div class="omni-search-filters" id="omniSearchFilters">
            <button type="button" class="omni-filter-pill active" data-group="">All</button>
            <button type="button" class="omni-filter-pill" data-group="documents">Documents</button>
            <button type="button" class="omni-filter-pill" data-group="parties">Parties</button>
            <button type="button" class="omni-filter-pill" data-group="products">Items / SKU</button>
            <button type="button" class="omni-filter-pill" data-group="payments">Payments & Bank</button>
            <button type="button" class="omni-filter-pill" data-group="accounting">Ledger Accounts</button>
          </div>

          <!-- Search Results Container -->
          <div class="omni-search-body" id="omniSearchResults">
            <div class="omni-search-empty-state">
              <i class="bi bi-command fs-1 text-muted opacity-50 mb-2"></i>
              <div class="fw-semibold text-secondary">Universal Omni-Search</div>
              <div class="small text-muted">Type an invoice number, customer name, GSTIN, barcode, or ledger title...</div>
              <div class="mt-3 d-flex justify-content-center gap-2">
                <span class="badge bg-light text-dark border">INV-2026</span>
                <span class="badge bg-light text-dark border">Sharma</span>
                <span class="badge bg-light text-dark border">HDFC</span>
                <span class="badge bg-light text-dark border">SKU-</span>
              </div>
            </div>
          </div>

          <!-- Search Footer / Tips -->
          <div class="omni-search-footer">
            <div class="d-flex align-items-center gap-3">
              <span><kbd class="omni-kbd">↑</kbd> <kbd class="omni-kbd">↓</kbd> Navigate</span>
              <span><kbd class="omni-kbd">↵</kbd> Open Record</span>
              <span><kbd class="omni-kbd">ESC</kbd> Close</span>
            </div>
            <div class="small text-muted" id="omniSearchStatus">
              Permission-aware tenant search
            </div>
          </div>
        </div>
      </div>
    `;

    document.body.insertAdjacentHTML('beforeend', modalHtml);

    searchModal = document.getElementById('omniSearchModal');
    searchInput = document.getElementById('omniSearchInput');
    searchResults = document.getElementById('omniSearchResults');

    // Backdrop click close
    document.getElementById('omniSearchBackdrop').addEventListener('click', function(e) {
      if (e.target === this) {
        closeOmniSearch();
      }
    });

    // Input events
    searchInput.addEventListener('input', function() {
      var query = this.value;
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(function() {
        executeSearch(query);
      }, 200);
    });

    // Keyboard navigation inside modal
    searchInput.addEventListener('keydown', handleKeyNavigation);

    // Group filter clicks
    var filtersContainer = document.getElementById('omniSearchFilters');
    if (filtersContainer) {
      filtersContainer.addEventListener('click', function(e) {
        var pill = e.target.closest('.omni-filter-pill');
        if (!pill) return;
        filtersContainer.querySelectorAll('.omni-filter-pill').forEach(function(p) { p.classList.remove('active'); });
        pill.classList.add('active');
        executeSearch(searchInput.value);
      });
    }
  }

  function getActiveFilter() {
    var activePill = document.querySelector('.omni-filter-pill.active');
    return activePill ? (activePill.getAttribute('data-group') || '') : '';
  }

  function openOmniSearch(initialQuery) {
    ensureSearchModal();
    var backdrop = document.getElementById('omniSearchBackdrop');
    backdrop.style.display = 'flex';
    document.body.classList.add('omni-search-open');
    if (initialQuery !== undefined) {
      searchInput.value = initialQuery;
    }
    searchInput.focus();
    searchInput.select();
    if (searchInput.value.trim().length > 0) {
      executeSearch(searchInput.value);
    }
  }

  function closeOmniSearch() {
    var backdrop = document.getElementById('omniSearchBackdrop');
    if (backdrop) {
      backdrop.style.display = 'none';
      document.body.classList.remove('omni-search-open');
    }
    if (abortController) {
      abortController.abort();
      abortController = null;
    }
    activeIndex = -1;
  }

  function handleKeyNavigation(e) {
    if (e.key === 'Escape') {
      e.preventDefault();
      closeOmniSearch();
      return;
    }

    var items = searchResults.querySelectorAll('.omni-search-item');
    if (!items.length) return;

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      activeIndex = (activeIndex + 1) >= items.length ? 0 : activeIndex + 1;
      updateActiveItem(items);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      activeIndex = (activeIndex - 1) < 0 ? items.length - 1 : activeIndex - 1;
      updateActiveItem(items);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (activeIndex >= 0 && activeIndex < items.length) {
        var targetLink = items[activeIndex].querySelector('.omni-item-main-link') || items[activeIndex];
        var href = targetLink.getAttribute('href') || targetLink.getAttribute('data-href');
        if (href && href !== '#') {
          window.location.href = href;
        } else {
          targetLink.click();
        }
      }
    }
  }

  function updateActiveItem(items) {
    items.forEach(function(item, idx) {
      if (idx === activeIndex) {
        item.classList.add('active');
        item.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      } else {
        item.classList.remove('active');
      }
    });
  }

  function executeSearch(query) {
    query = (query || '').trim();
    var group = getActiveFilter();
    var statusEl = document.getElementById('omniSearchStatus');

    if (!query) {
      searchResults.innerHTML = `
        <div class="omni-search-empty-state">
          <i class="bi bi-command fs-1 text-muted opacity-50 mb-2"></i>
          <div class="fw-semibold text-secondary">Universal Omni-Search</div>
          <div class="small text-muted">Type an invoice number, customer name, GSTIN, barcode, or ledger title...</div>
        </div>
      `;
      if (statusEl) statusEl.textContent = 'Permission-aware tenant search';
      return;
    }

    if (abortController) {
      abortController.abort();
    }
    abortController = new AbortController();

    searchResults.innerHTML = `
      <div class="text-center py-5">
        <div class="spinner-border spinner-border-sm text-primary" role="status"></div>
        <div class="mt-2 text-muted small">Searching across ERP databases...</div>
      </div>
    `;

    var url = '/api/v1/search/?q=' + encodeURIComponent(query);
    if (group) {
      url += '&group=' + encodeURIComponent(group);
    }

    fetch(url, { credentials: 'same-origin', signal: abortController.signal })
      .then(function(res) {
        if (!res.ok) throw new Error('Search failed with HTTP ' + res.status);
        return res.json();
      })
      .then(function(data) {
        renderResults(data, query);
      })
      .catch(function(err) {
        if (err.name === 'AbortError') return;
        searchResults.innerHTML = `
          <div class="alert alert-danger m-3 small">
            <i class="bi bi-exclamation-octagon me-1"></i>Search error: ${err.message || 'Unable to retrieve search results.'}
          </div>
        `;
      });
  }

  function escapeHtml(text) {
    var div = document.createElement('div');
    div.textContent = text || '';
    return div.innerHTML;
  }

  function highlightMatch(text, query) {
    if (!text || !query) return escapeHtml(text);
    var escaped = escapeHtml(text);
    var safeQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    var reg = new RegExp('(' + safeQuery + ')', 'gi');
    return escaped.replace(reg, '<mark class="omni-highlight">$1</mark>');
  }

  function renderResults(data, query) {
    var statusEl = document.getElementById('omniSearchStatus');
    activeIndex = -1;

    if (!data || data.total_results === 0 || !data.groups) {
      searchResults.innerHTML = `
        <div class="omni-search-empty-state">
          <i class="bi bi-search text-muted opacity-50 fs-2 mb-2"></i>
          <div class="fw-semibold text-secondary">No matching records found</div>
          <div class="small text-muted">No documents, parties, items, or accounts matched "<strong>${escapeHtml(query)}</strong>".</div>
        </div>
      `;
      if (statusEl) statusEl.textContent = '0 results found';
      return;
    }

    if (statusEl) {
      statusEl.textContent = `${data.total_results} matching result${data.total_results === 1 ? '' : 's'}`;
    }

    var groupTitles = {
      documents: { title: 'Documents & Orders', icon: 'bi-file-earmark-text' },
      parties: { title: 'Parties (Customers & Suppliers)', icon: 'bi-people' },
      products: { title: 'Products & Inventory', icon: 'bi-box-seam' },
      payments: { title: 'Payments & Bank Transactions', icon: 'bi-cash-coin' },
      accounting: { title: 'Ledger Accounts & JVs', icon: 'bi-journal-bookmark' }
    };

    var html = '';

    Object.keys(data.groups).forEach(function(grpKey) {
      var items = data.groups[grpKey];
      if (!items || !items.length) return;

      var grpMeta = groupTitles[grpKey] || { title: grpKey.toUpperCase(), icon: 'bi-folder' };

      html += `
        <div class="omni-search-group">
          <div class="omni-group-header">
            <i class="bi ${grpMeta.icon} me-1 text-primary"></i>
            <span>${grpMeta.title}</span>
            <span class="badge bg-light text-secondary ms-auto font-monospace">${items.length}</span>
          </div>
          <div class="omni-group-items">
      `;

      items.forEach(function(item) {
        var contextChipsHtml = '';
        if (item.context_chips && item.context_chips.length) {
          contextChipsHtml = '<div class="omni-context-chips mt-1">';
          item.context_chips.forEach(function(chip) {
            contextChipsHtml += `
              <span class="omni-chip" title="${escapeHtml(chip.label)}: ${escapeHtml(chip.value)}">
                <span class="omni-chip-lbl">${escapeHtml(chip.label)}:</span>
                <span class="omni-chip-val">${escapeHtml(chip.value)}</span>
              </span>
            `;
          });
          contextChipsHtml += '</div>';
        }

        var quickActionsHtml = '';
        if (item.quick_actions && item.quick_actions.length) {
          quickActionsHtml = '<div class="omni-quick-actions ms-auto d-flex gap-1">';
          item.quick_actions.forEach(function(qa) {
            quickActionsHtml += `
              <a href="${qa.url}" class="btn btn-xs btn-outline-secondary omni-btn-qa" title="${escapeHtml(qa.label)}">
                ${escapeHtml(qa.label)}
              </a>
            `;
          });
          quickActionsHtml += '</div>';
        }

        // Traceability drawer trigger support
        var traceBtnHtml = '';
        if (item.type === 'invoice' || item.type === 'order' || item.type === 'bank_transaction' || item.type === 'payment') {
          traceBtnHtml = `
            <button type="button" class="btn btn-xs btn-outline-info omni-trace-btn ms-1"
                    data-trace-type="${item.type}"
                    data-trace-id="${item.id}"
                    data-trace-code="${escapeHtml(item.code)}"
                    title="Inspect Source Provenance">
              <i class="bi bi-diagram-3"></i>
            </button>
          `;
        }

        html += `
          <div class="omni-search-item" data-id="${item.id}" data-type="${item.type}">
            <div class="omni-item-icon">
              <i class="bi ${item.icon || 'bi-file-text'}"></i>
            </div>
            <div class="omni-item-content">
              <div class="d-flex align-items-center gap-2">
                <a href="${item.url}" class="omni-item-main-link fw-bold text-dark text-decoration-none">
                  ${highlightMatch(item.code, query)}
                </a>
                <span class="badge ${item.badge_class || 'badge-soft-secondary'} small">${escapeHtml(item.status)}</span>
                ${item.title ? `<span class="omni-item-title text-truncate">${highlightMatch(item.title, query)}</span>` : ''}
              </div>
              <div class="omni-item-subtitle small text-muted text-truncate">
                ${highlightMatch(item.subtitle, query)}
              </div>
              ${contextChipsHtml}
            </div>
            ${traceBtnHtml}
            ${quickActionsHtml}
          </div>
        `;
      });

      html += `
          </div>
        </div>
      `;
    });

    searchResults.innerHTML = html;

    // Attach listeners for trace buttons to integrate with universal_clickable_content.js
    searchResults.querySelectorAll('.omni-trace-btn').forEach(function(btn) {
      btn.addEventListener('click', function(e) {
        e.stopPropagation();
        e.preventDefault();
        var traceType = this.getAttribute('data-trace-type');
        var traceId = this.getAttribute('data-trace-id');
        var traceCode = this.getAttribute('data-trace-code');
        
        // Check if universal source drawer exists or can be opened
        var drawerEl = document.getElementById('universalSourceDrawer');
        if (window.bootstrap && drawerEl) {
          var bsOffcanvas = bootstrap.Offcanvas.getOrCreateInstance(drawerEl);
          bsOffcanvas.show();
          // Load relationships
          fetch('/api/v1/identity/relationships/?type=' + encodeURIComponent(traceType) + '&id=' + encodeURIComponent(traceId))
            .then(function(r) { return r.json(); })
            .then(function(res) {
              if (window.BillentraClickableContent && typeof window.BillentraClickableContent.renderDrawer === 'function') {
                window.BillentraClickableContent.renderDrawer(res);
              }
            });
        }
      });
    });

    // Make rows clickable directly
    searchResults.querySelectorAll('.omni-search-item').forEach(function(row) {
      row.addEventListener('click', function(e) {
        if (e.target.closest('a') || e.target.closest('button')) return;
        var link = row.querySelector('.omni-item-main-link');
        if (link && link.href) {
          window.location.href = link.href;
        }
      });
    });
  }

  // Global Keyboard Listener for Ctrl+K / Cmd+K
  document.addEventListener('keydown', function(e) {
    if ((e.ctrlKey || e.metaKey) && (e.key === 'k' || e.key === 'K')) {
      var tag = (e.target && e.target.tagName) ? e.target.tagName.toUpperCase() : '';
      var isInput = tag === 'INPUT' || tag === 'TEXTAREA' || e.target.isContentEditable;
      // Allow opening unless already active inside the omniSearchInput
      if (e.target && e.target.id === 'omniSearchInput') {
        return;
      }
      e.preventDefault();
      var overlay = document.getElementById('omniSearchOverlay');
      if (overlay && overlay.classList.contains('is-open')) {
        closeOmniSearch();
      } else {
        openOmniSearch();
      }
    }
  });

  // Global API
  window.BillentraOmniSearch = {
    open: openOmniSearch,
    close: closeOmniSearch,
    search: executeSearch
  };

  // Bind any elements with [data-action="omni-search"] or #globalSearchTrigger
  document.addEventListener('DOMContentLoaded', function() {
    document.querySelectorAll('[data-action="omni-search"], #globalSearchTrigger, .global-search-trigger').forEach(function(el) {
      el.addEventListener('click', function(e) {
        e.preventDefault();
        openOmniSearch();
      });
    });
  });

})();
