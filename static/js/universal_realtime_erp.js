/**
 * Billentra ERP — Universal Real-Time Live Architecture (Step 73.48)
 * Connects browser sessions to tenant/company-scoped Channels WebSocket endpoint:
 *   ws/erp/live/
 * 
 * Features:
 * 1. Automatic connection with auth session.
 * 2. Tenant & Company isolation: messages scoped to authorized tenant/company.
 * 3. Graceful reconnection with exponential backoff.
 * 4. Heartbeat ping/pong every 25 seconds.
 * 5. Visual live-pulse indicator with 'Live', 'Syncing', 'Polling', 'Offline'.
 * 6. True cursor-based Polling fallback when WebSocket is unavailable.
 * 7. Idempotent event handling (tracking event_id).
 * 8. Active Page-Level Subscribers for:
 *    - Bank Book & Banking feeds
 *    - Balance Sheet, Day Book, Roj Namcha, Trial Balance, P&L
 *    - Invoices, Orders, Payments, Expenses, and Wallets
 *    without hard reloads, preserving filters/pagination.
 */

(function () {
  'use strict';

  var seenEventIds = new Set();
  var lastCursorId = 0;
  var ws = null;
  var reconnectAttempts = 0;
  var maxReconnectAttempts = 8;
  var pingInterval = null;
  var pollInterval = null;
  var isConnected = false;
  var isPollingMode = false;

  function getWsUrl() {
    var loc = window.location;
    var proto = loc.protocol === 'https:' ? 'wss:' : 'ws:';
    return proto + '//' + loc.host + '/ws/erp/live/';
  }

  function updateStatusIndicator(status) {
    var badge = document.getElementById('erp-live-indicator');
    if (!badge) {
      var topbar = document.querySelector('.topbar-left, .topbar, .navbar, header');
      if (topbar) {
        badge = document.createElement('div');
        badge.id = 'erp-live-indicator';
        badge.className = 'd-inline-flex align-items-center gap-1 ms-2 px-2 py-1 rounded-pill small text-muted';
        badge.style.fontSize = '11px';
        badge.style.border = '1px solid #e2e8f0';
        badge.style.background = '#f8fafc';
        badge.innerHTML = '<span class="status-dot rounded-circle" style="width:8px;height:8px;background:#94a3b8;display:inline-block;"></span> <span class="status-text">Connecting</span>';
        topbar.appendChild(badge);
      }
    }

    if (badge) {
      var dot = badge.querySelector('.status-dot');
      var text = badge.querySelector('.status-text');
      if (status === 'connected') {
        if (dot) dot.style.background = '#10b981';
        if (text) text.textContent = 'Live';
        badge.title = 'Real-time WebSocket connection active';
      } else if (status === 'polling') {
        if (dot) dot.style.background = '#3b82f6';
        if (text) text.textContent = 'Polling';
        badge.title = 'WebSocket fallback: Cursor polling active';
      } else if (status === 'syncing') {
        if (dot) dot.style.background = '#f59e0b';
        if (text) text.textContent = 'Syncing';
        badge.title = 'Refreshing authoritative data...';
      } else {
        if (dot) dot.style.background = '#94a3b8';
        if (text) text.textContent = 'Offline';
        badge.title = 'Real-time connection inactive';
      }
    }
  }

  // Active Page Level Refresh Engine
  function refreshActivePageView(entityType, eventData) {
    var path = window.location.pathname;

    // Check if current page corresponds to the incoming event
    var isRelevant = false;
    if (entityType === 'voucher' && (path.indexOf('day-book') !== -1 || path.indexOf('roj-namcha') !== -1 || path.indexOf('balance-sheet') !== -1 || path.indexOf('journal-vouchers') !== -1 || path.indexOf('bank-book') !== -1)) {
      isRelevant = true;
    } else if (entityType === 'invoice' && (path.indexOf('/commerce/invoices/') !== -1 || path.indexOf('dashboard') !== -1)) {
      isRelevant = true;
    } else if (entityType === 'order' && (path.indexOf('/commerce/orders/') !== -1 || path.indexOf('dashboard') !== -1)) {
      isRelevant = true;
    } else if (entityType === 'payment' && (path.indexOf('/commerce/payments/') !== -1 || path.indexOf('bank') !== -1)) {
      isRelevant = true;
    } else if (entityType === 'expense' && (path.indexOf('/accounts/expenses/') !== -1 || path.indexOf('day-book') !== -1)) {
      isRelevant = true;
    } else if (entityType === 'bank_transaction' && (path.indexOf('bank-book') !== -1 || path.indexOf('reconcile') !== -1 || path.indexOf('transactions') !== -1)) {
      isRelevant = true;
    }

    if (!isRelevant) return;

    updateStatusIndicator('syncing');

    // Perform partial background fetch to reload table or container if available
    var container = document.querySelector('[data-master-list-wrap], .ds-page, #main-table, table.ds-table');
    if (container && window.fetch) {
      var currentUrl = window.location.href;
      fetch(currentUrl, {
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
      })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.text();
      })
      .then(function (htmlText) {
        var parser = new DOMParser();
        var doc = parser.parseFromString(htmlText, 'text/html');
        
        // Target table body or container update
        var newTableBody = doc.querySelector('table.ds-table tbody, table tbody');
        var curTableBody = document.querySelector('table.ds-table tbody, table tbody');
        if (newTableBody && curTableBody) {
          curTableBody.innerHTML = newTableBody.innerHTML;
        }

        // Update KPI summary cards if present
        var newKpi = doc.querySelector('.ds-kpi-grid');
        var curKpi = document.querySelector('.ds-kpi-grid');
        if (newKpi && curKpi) {
          curKpi.innerHTML = newKpi.innerHTML;
        }

        updateStatusIndicator(isConnected ? 'connected' : (isPollingMode ? 'polling' : 'offline'));
      })
      .catch(function (err) {
        console.warn('[Billentra ERP Live] Partial page sync notice:', err);
        updateStatusIndicator(isConnected ? 'connected' : (isPollingMode ? 'polling' : 'offline'));
      });
    }
  }

  function handleErpMessage(data) {
    if (!data) return;

    if (data.type === 'pong') {
      return;
    }

    var eventId = data.event_id;
    if (eventId) {
      if (seenEventIds.has(eventId)) {
        return; // Idempotent deduplication
      }
      seenEventIds.add(eventId);
      if (seenEventIds.size > 500) {
        var first = seenEventIds.values().next().value;
        seenEventIds.delete(first);
      }
    }

    if (data.id && data.id > lastCursorId) {
      lastCursorId = data.id;
    }

    // Trigger visual toast or event notification
    if (data.event_type && data.action) {
      if (window.dispatchEvent) {
        var ce = new CustomEvent('erp:live-event', { detail: data });
        window.dispatchEvent(ce);
      }

      // If user is viewing a row with matching entity_id, highlight it
      var row = document.querySelector('[data-entity-id="' + data.entity_id + '"]');
      if (row) {
        row.classList.add('table-warning');
        setTimeout(function () {
          row.classList.remove('table-warning');
        }, 3000);
      }

      // Refresh page view dynamically
      refreshActivePageView(data.entity_type, data);
    }
  }

  function pollFallback() {
    var pollUrl = '/api/v1/realtime/health/?poll=1&limit=25';
    if (lastCursorId > 0) {
      pollUrl += '&after_id=' + lastCursorId;
    }

    fetch(pollUrl, { credentials: 'same-origin', headers: { 'Accept': 'application/json' } })
      .then(function (res) {
        if (!res.ok) throw new Error('Poll status: ' + res.status);
        return res.json();
      })
      .then(function (info) {
        if (info.events && info.events.length > 0) {
          info.events.forEach(function (ev) {
            if (ev.payload) {
              ev.payload.id = ev.id;
              handleErpMessage(ev.payload);
            }
          });
        }
        if (info.latest_cursor) {
          lastCursorId = info.latest_cursor;
        }
      })
      .catch(function () {});
  }

  function startPollingFallback() {
    isPollingMode = true;
    updateStatusIndicator('polling');
    pollFallback(); // Immediate first fetch
    if (!pollInterval) {
      pollInterval = setInterval(pollFallback, 10000);
    }
  }

  function stopPollingFallback() {
    isPollingMode = false;
    if (pollInterval) {
      clearInterval(pollInterval);
      pollInterval = null;
    }
  }

  function connect() {
    try {
      ws = new WebSocket(getWsUrl());
    } catch (e) {
      startPollingFallback();
      return;
    }

    ws.onopen = function () {
      isConnected = true;
      reconnectAttempts = 0;
      stopPollingFallback();
      updateStatusIndicator('connected');

      // Heartbeat ping every 25 seconds
      if (pingInterval) clearInterval(pingInterval);
      pingInterval = setInterval(function () {
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'ping', timestamp: Date.now() }));
        }
      }, 25000);
    };

    ws.onmessage = function (evt) {
      try {
        var data = JSON.parse(evt.data);
        handleErpMessage(data);
      } catch (err) {
        console.warn('[Billentra ERP Live] JSON parse error', err);
      }
    };

    ws.onclose = function (evt) {
      isConnected = false;
      if (pingInterval) clearInterval(pingInterval);
      updateStatusIndicator('offline');

      if (evt.code === 4401) {
        return; // Unauthenticated
      }

      if (reconnectAttempts < maxReconnectAttempts) {
        reconnectAttempts++;
        var delay = Math.min(1000 * Math.pow(1.5, reconnectAttempts), 15000);
        setTimeout(connect, delay);
      } else {
        startPollingFallback();
      }
    };

    ws.onerror = function () {
      try { ws.close(); } catch (e) {}
    };
  }

  // Auto-connect once DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', connect);
  } else {
    connect();
  }

  // Public API
  window.BillentraLive = {
    connect: connect,
    pollNow: pollFallback,
    getStatus: function () {
      return isConnected ? 'connected' : (isPollingMode ? 'polling' : 'offline');
    }
  };
})();
