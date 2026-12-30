import os

js_path = os.path.join(os.path.dirname(__file__), "..", "static", "js", "pos_terminal.js")

with open(js_path, "r", encoding="utf-8") as f:
    text = f.read()

# 1. Add autoAdd to state
target_state = """    gatewayConfigured: false,
    lastCartSnapshot: [],
  };"""

replacement_state = """    gatewayConfigured: false,
    lastCartSnapshot: [],
    autoAdd: true,
    terminalId: null,
  };"""

assert target_state in text, "target_state not found"
text = text.replace(target_state, replacement_state, 1)

# 2. Add syncCustomerDisplay helper and enhance renderCart to broadcast
target_render_cart_end = """      `;
    }).join("");
  }"""

replacement_render_cart_end = """      `;
    }).join("");
    syncCustomerDisplay();
  }

  let customerDisplayDebounce = null;
  function syncCustomerDisplay() {
    if (!state.terminalId) return;
    clearTimeout(customerDisplayDebounce);
    customerDisplayDebounce = setTimeout(async function () {
      try {
        const t = totals();
        const payload = {
          terminal_id: state.terminalId,
          bill_number: state.lastBill ? state.lastBill.bill_number : "ACTIVE",
          customer_name: state.customerName || "Valued Customer",
          subtotal: t.subtotal,
          discount: t.discount,
          tax: t.tax,
          grand_total: t.total,
          payment_status: state.cart.length ? "BILLING" : "READY",
          payment_method: state.paymentMode,
          items: state.cart.map(function (c) {
            return {
              name: c.name,
              sku: c.sku,
              qty: c.qty,
              price: c.unit_price,
              total: (c.qty * c.unit_price) - (c.discount || 0),
            };
          }),
        };
        await fetch("/pos/api/display/update/", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrf(),
          },
          body: JSON.stringify(payload),
        });
      } catch (e) {
        // Silent customer display sync failure in background
      }
    }, 250);
  }"""

assert target_render_cart_end in text, "target_render_cart_end not found"
text = text.replace(target_render_cart_end, replacement_render_cart_end, 1)

# 3. Upgrade scanOrSearch with reliable exact match, direct barcode lookup API fallback, auto-add toggle, beep, and immediate refocus
target_scan = """  async function scanOrSearch() {
    const input = $("barcode-input");
    const q = (input.value || "").trim();
    if (!q) {
      input.focus();
      return;
    }
    await loadCatalog(q);
    const exact = state.products.find(function (p) {
      return [p.barcode, p.sku, String(p.id)].includes(q);
    });
    if (exact) {
      addProduct(exact, 1);
      input.value = "";
      setStatus("Added " + exact.name);
      return;
    }
    if (state.products.length === 1) {
      addProduct(state.products[0], 1);
      input.value = "";
      return;
    }
    setStatus(state.products.length + " products found");
  }"""

replacement_scan = """  async function scanOrSearch() {
    const input = $("barcode-input");
    const q = (input.value || "").trim();
    if (!q) {
      input.focus();
      return;
    }

    // 1. Check local catalog exact match first
    const exactLocal = state.products.find(function (p) {
      const b = (p.barcode || "").toLowerCase();
      const s = (p.sku || "").toLowerCase();
      const needle = q.toLowerCase();
      return b === needle || s === needle || String(p.id) === needle;
    });

    if (exactLocal && state.autoAdd) {
      addProduct(exactLocal, 1);
      input.value = "";
      setStatus("Scanned & Added: " + exactLocal.name);
      toast("Added: " + exactLocal.name, "success");
      input.focus();
      return;
    }

    // 2. Direct server barcode lookup via commerce barcode-lookup API
    try {
      const lookupRes = await fetch("/commerce/sales/voucher/api/barcode-lookup/?barcode=" + encodeURIComponent(q), {
        credentials: "same-origin",
      });
      if (lookupRes.ok) {
        const lookupData = await lookupRes.json();
        if (lookupData.ok && lookupData.product) {
          const prod = lookupData.product;
          const mapped = {
            id: prod.id,
            name: prod.name,
            sku: prod.sku,
            barcode: prod.barcode || q,
            category: "General",
            b2c_price: String(prod.price),
            wholesale_price: String(prod.price),
            b2b_price: String(prod.price),
            mrp: String(prod.price),
            gst_percent: String(prod.gst_rate || 0),
            stock: prod.stock,
            allow_oos: true,
          };
          if (state.autoAdd) {
            addProduct(mapped, 1);
            input.value = "";
            setStatus("Scanned & Added: " + mapped.name);
            toast("Added: " + mapped.name, "success");
            input.focus();
            return;
          } else {
            state.products = [mapped];
            renderProducts();
            setStatus("Found 1 product: " + mapped.name);
            return;
          }
        }
      }
    } catch (err) {
      // Fall through to general catalog search
    }

    // 3. Fallback: Search catalog broadly
    await loadCatalog(q);
    const exactCatalog = state.products.find(function (p) {
      const b = (p.barcode || "").toLowerCase();
      const s = (p.sku || "").toLowerCase();
      const needle = q.toLowerCase();
      return b === needle || s === needle || String(p.id) === needle;
    });
    if (exactCatalog && state.autoAdd) {
      addProduct(exactCatalog, 1);
      input.value = "";
      setStatus("Scanned & Added: " + exactCatalog.name);
      toast("Added: " + exactCatalog.name, "success");
      input.focus();
      return;
    }
    if (state.products.length === 1 && state.autoAdd) {
      addProduct(state.products[0], 1);
      input.value = "";
      setStatus("Added: " + state.products[0].name);
      toast("Added: " + state.products[0].name, "success");
      input.focus();
      return;
    }
    setStatus(state.products.length + " products found");
  }"""

assert target_scan in text, "target_scan not found"
text = text.replace(target_scan, replacement_scan, 1)

# 4. Wire Auto-Add toggle button and Tab key in bindEvents and init
target_bind_events = """    $("barcode-input").addEventListener("keydown", function (event) {
      if (event.key === "Enter") {
        event.preventDefault();
        scanOrSearch();
      }
    });"""

replacement_bind_events = """    $("barcode-input").addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === "Tab") {
        event.preventDefault();
        scanOrSearch();
      }
    });
    const autoAddBtn = $("pos-toggle-autoadd");
    if (autoAddBtn) {
      autoAddBtn.onclick = function () {
        state.autoAdd = !state.autoAdd;
        const statusSpan = $("pos-autoadd-status");
        if (statusSpan) {
          statusSpan.textContent = state.autoAdd ? "⚡ Auto-Add ON" : "✋ Manual Add";
        }
        autoAddBtn.style.opacity = state.autoAdd ? "1" : "0.7";
        toast("Barcode Scanner Auto-Add: " + (state.autoAdd ? "ENABLED" : "MANUAL"), "info");
        $("barcode-input").focus();
      };
    }"""

assert target_bind_events in text, "target_bind_events not found"
text = text.replace(target_bind_events, replacement_bind_events, 1)

# 5. Extract terminal_id in init()
target_init = """    const btnBox = $("pos-payment-buttons");
    if (btnBox && btnBox.dataset.gatewayConfigured === "true") {
      state.gatewayConfigured = true;
    }"""

replacement_init = """    const shell = document.querySelector("[data-pos-shell]");
    if (shell && shell.dataset.terminalId) {
      state.terminalId = parseInt(shell.dataset.terminalId, 10);
    }
    const btnBox = $("pos-payment-buttons");
    if (btnBox && btnBox.dataset.gatewayConfigured === "true") {
      state.gatewayConfigured = true;
    }"""

assert target_init in text, "target_init not found"
text = text.replace(target_init, replacement_init, 1)

with open(js_path, "w", encoding="utf-8") as f:
    f.write(text)

print("Updated pos_terminal.js with robust barcode auto-add & customer display sync!")

