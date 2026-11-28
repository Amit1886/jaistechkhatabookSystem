/**
 * Billentra Keyboard-First Sales Manager
 * Extends and coordinates with existing add_order_pc_busy.js shortcuts.
 *
 * EXISTING shortcuts (do NOT override - defined in add_order_pc_busy.js):
 *   F1 → Help panel
 *   F2 → Party search / modal-context confirm
 *   F3 → Item/product search
 *   F4 → Add row
 *   F5 → Save/submit
 *   F7 → Print
 *   F8 → Bill sundry
 *   F9 → Discount
 *   F10 → Finish / payment section
 *   Esc → Close modal / clear field
 *   Ctrl+Enter → Save
 *   Tab / Shift+Tab → Field navigation
 *   Arrow Up/Down → Cart row navigation
 *
 * ADDED by this module:
 *   F6  → Focus qty on selected/active cart row  (not assigned in pc_busy)
 *   F11 → Toggle Smart Page mode (beginner ↔ advanced)
 *   Ctrl+K is handled by omni_search_modal.js — explicitly NOT intercepted here.
 */

(() => {
  "use strict";

  // Guard: only run on sales voucher or add-order pages
  const IS_SALES_PAGE =
    document.querySelector(".busy-voucher-single, .busy-order-pc, [data-billentra-sales-page]");
  if (!IS_SALES_PAGE) return;

  // Guard: Ctrl+K — do NOT intercept, leave it to omni_search_modal.js
  // This module's keydown listener explicitly skips ctrlKey+K.

  /* ===== Scanner anti-trigger guard =====
   * When scanner input is focused, suppress F-key shortcut processing.
   * Scanners emit rapid keypresses that could mis-trigger shortcuts.
   */
  function isScannerFocused() {
    const el = document.activeElement;
    if (!el) return false;
    return (
      el.id === "barcodeScannerInput" ||
      el.dataset?.role === "scanner" ||
      el.classList.contains("scanner-input")
    );
  }

  /* ===== F6: Focus qty on active/selected cart row ===== */
  function focusActiveRowQty() {
    // Try focused row first
    const focused = document.activeElement;
    let row = focused?.closest?.("tr[data-row-index], tr.item-row, tr.order-item-row");
    if (!row) {
      // Fall back to last row in tbody
      const rows = document.querySelectorAll(
        "#orderBody tr[data-row-index], #orderBody tr.item-row, #pcBusyBody tr"
      );
      row = rows[rows.length - 1] || null;
    }
    if (!row) return;
    const qtyInput = row.querySelector(
      'input[name="qty"], input[name^="qty"], input.qty-input, [data-field="qty"] input'
    );
    if (qtyInput) {
      qtyInput.focus();
      qtyInput.select?.();
    }
  }

  /* ===== F11: Cycle Smart Page mode ===== */
  function cycleSmartMode() {
    if (!window.BillentraSmartPage) return;
    const root = document.querySelector("[data-smart-page]");
    if (!root) return;
    const current = root.getAttribute("data-smart-mode") || "beginner";
    const cycle = { beginner: "advanced", advanced: "super_advanced", super_advanced: "beginner" };
    const next = cycle[current] || "advanced";
    // Don't allow super_advanced unless the button is visible
    const saBtn = document.querySelector('.smart-mode-btn[data-mode="super_advanced"]');
    const resolved = (next === "super_advanced" && !saBtn) ? "beginner" : next;
    window.BillentraSmartPage.applyMode(resolved);
    showToast(`Mode: ${resolved.replace("_", " ")}`, 1200);
  }

  /* ===== Lightweight toast ===== */
  function showToast(msg, duration = 2000) {
    let toast = document.getElementById("bkbToast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "bkbToast";
      Object.assign(toast.style, {
        position: "fixed",
        bottom: "1.5rem",
        right: "1.5rem",
        background: "#0f172a",
        color: "#f1f5f9",
        padding: "0.5rem 1rem",
        borderRadius: "8px",
        fontSize: "0.85rem",
        fontWeight: "600",
        zIndex: "9999",
        opacity: "0",
        transition: "opacity 0.15s",
        pointerEvents: "none",
      });
      document.body.appendChild(toast);
    }
    toast.textContent = msg;
    toast.style.opacity = "1";
    clearTimeout(toast._t);
    toast._t = setTimeout(() => { toast.style.opacity = "0"; }, duration);
  }

  /* ===== Additional keydown handler ===== */
  document.addEventListener("keydown", (e) => {
    // Never intercept Ctrl+K (global omni search)
    if ((e.ctrlKey || e.metaKey) && e.key === "k") return;

    // Do not add extra F-key shortcuts while scanner is focused
    if (isScannerFocused()) return;

    if (e.key === "F6") {
      e.preventDefault();
      focusActiveRowQty();
      return;
    }

    if (e.key === "F11") {
      e.preventDefault();
      cycleSmartMode();
      return;
    }
  }, true); // capture phase so we can intercept before pc_busy if needed

  /* ===== Accessible focus indicator ===== */
  const style = document.createElement("style");
  style.textContent = `
    :focus-visible {
      outline: 2px solid #2563eb !important;
      outline-offset: 2px !important;
      border-radius: 3px;
    }
    .bkb-active-row {
      background: #eff6ff !important;
    }
  `;
  document.head.appendChild(style);

  /* ===== Keyboard shortcut help panel (Billentra additions) ===== */
  document.addEventListener("DOMContentLoaded", () => {
    // Inject F6/F11 entries into existing help panel if present
    const grid = document.querySelector(".shortcuts-grid");
    if (grid) {
      const addEntry = (key, label) => {
        const div = document.createElement("div");
        div.className = "shortcut-item";
        div.innerHTML = `<kbd class="fw-bold">${key}</kbd> <span>${label}</span>`;
        grid.appendChild(div);
      };
      addEntry("F6", "Focus Qty — Active Row");
      addEntry("F11", "Toggle Beginner / Advanced");
      addEntry("Ctrl+K", "Universal Search (global)");
    }

    // Prefill party if ?party= is in URL and party field is present
    const urlParams = new URLSearchParams(window.location.search);
    const partyId = urlParams.get("party");
    if (partyId) {
      // Try hidden input, then select, then data-party-id
      const partyHidden = document.querySelector('input[name="party"][type="hidden"]');
      const partySelect = document.querySelector('select[name="party"], #partySelect');
      if (partyHidden && !partyHidden.value) partyHidden.value = partyId;
      if (partySelect) {
        const opt = partySelect.querySelector(`option[value="${CSS.escape(partyId)}"]`);
        if (opt) {
          partySelect.value = partyId;
          partySelect.dispatchEvent(new Event("change", { bubbles: true }));
        }
      }
      // Trigger existing pc_busy party search if window function exists
      if (typeof window.prefillPartyById === "function") {
        window.prefillPartyById(partyId);
      }
    }
  });

  // Expose module
  window.BillentraKeyboardSales = { focusActiveRowQty, cycleSmartMode, showToast };
})();
