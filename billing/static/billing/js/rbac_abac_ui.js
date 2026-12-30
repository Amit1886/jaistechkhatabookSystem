/* ===========================================================================
 * STEP 2C-B — Enterprise Access Control (RBAC + ABAC) visual UI.
 *
 * Design rules enforced here:
 *   * The browser NEVER sees or writes condition JSON.  It exchanges *visual*
 *     descriptors ({type, object, attribute, operator, value}) which the server
 *     translates to canonical conditions (enterprise_control/abac_ui.py) and
 *     validates through enterprise_control/abac_service.py.
 *   * There is NO second evaluator.  "Test Access" and "Why?" both POST/GET to
 *     the backend, which runs the Step 2C-A engine.
 *   * Batched reads only.  One payload on page load (embedded), one response per
 *     mutation — never a request per permission row.
 *   * Every state carries an icon *and* a word: nothing depends on colour alone.
 * =========================================================================== */
(function () {
  "use strict";

  var card = document.getElementById("rbacCard");
  var payloadEl = document.getElementById("abacPayload");
  if (!card || !payloadEl) return;

  var STATE = {
    abac: null,
    catalog: null,
    rowByKey: new Map(),
    currentKey: null,
    editRuleId: null,
    conds: [],
    testContext: {},
    busy: false
  };

  try {
    STATE.abac = JSON.parse(payloadEl.textContent || "{}");
  } catch (e) {
    STATE.abac = {};
  }
  STATE.catalog = STATE.abac.catalog || { objects: [], presets: [], relation_targets: [], logics: [], effects: [], operators: [] };

  var URLS = {
    payload: card.dataset.abacUrl,
    create: card.dataset.abacCreateUrl,
    update: card.dataset.abacUpdateUrl,
    remove: card.dataset.abacDeleteUrl,
    duplicate: card.dataset.abacDuplicateUrl,
    test: card.dataset.abacTestUrl,
    explain: card.dataset.abacExplainUrl
  };

  /* ------------------------------------------------------------- helpers -- */
  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function csrfToken() {
    var m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    if (m) return decodeURIComponent(m[1]);
    var i = document.querySelector("input[name=csrfmiddlewaretoken]");
    return i ? i.value : "";
  }
  function post(url, body) {
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
        "X-Requested-With": "XMLHttpRequest"
      },
      body: JSON.stringify(body || {})
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        return { ok: res.ok, status: res.status, data: data };
      });
    }).catch(function (err) {
      return { ok: false, status: 0, data: { success: false, message: String(err) } };
    });
  }
  function getJson(url) {
    return fetch(url, { credentials: "same-origin", headers: { "X-Requested-With": "XMLHttpRequest" } })
      .then(function (r) { return r.json().catch(function () { return {}; }); })
      .catch(function (err) { return { success: false, message: String(err) }; });
  }
  function flash(kind, text) {
    var el = $("rbacAlert");
    if (!el) return;
    el.className = "alert alert-" + kind + " mt-3 mb-0 py-2 small";
    el.textContent = text;
    el.classList.remove("d-none");
  }
  function clearFlash() {
    var el = $("rbacAlert");
    if (!el) return;
    el.classList.add("d-none");
    el.textContent = "";
  }
  function plural(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }

  /* ------------------------------------------------------- catalog access -- */
  function objects() { return STATE.catalog.objects || []; }
  function objectDef(key) {
    var list = objects();
    for (var i = 0; i < list.length; i++) if (list[i].value === key) return list[i];
    return null;
  }
  function attributeDef(objKey, attrKey) {
    var o = objectDef(objKey);
    if (!o) return null;
    var attrs = o.attributes || [];
    for (var i = 0; i < attrs.length; i++) if (attrs[i].value === attrKey) return attrs[i];
    return null;
  }
  function firstObject() {
    var list = objects();
    for (var i = 0; i < list.length; i++) {
      if (list[i].value === "order") return list[i].value;
    }
    return list.length ? list[0].value : "";
  }

  /* ------------------------------------------------- per-key ABAC summary -- */
  function rulesFor(key) {
    var map = (STATE.abac && STATE.abac.rules) || {};
    return map[key] || [];
  }

  function abacSummary(key) {
    var rules = rulesFor(key);
    var active = rules.filter(function (r) { return r.is_active; });
    var allow = active.filter(function (r) { return r.effect === "allow"; }).length;
    var deny = active.filter(function (r) { return r.effect === "deny"; }).length;
    var state, label, tone, detail;
    if (deny > 0) {
      state = "deny"; label = "ABAC Deny"; tone = "deny";
      detail = plural(deny, "deny rule");
    } else if (allow > 0) {
      state = "restricted"; label = "ABAC Restricted"; tone = "restricted";
      detail = plural(active.length, "rule");
    } else if (rules.length) {
      state = "disabled"; label = "Conditions Off"; tone = "disabled";
      detail = plural(rules.length - active.length, "disabled rule");
    } else {
      state = "none"; label = "No Conditions"; tone = "none"; detail = "";
    }
    var words = [label];
    if (detail) words.push(detail);
    var search = words.join(" ").toLowerCase();
    active.slice(0, 3).forEach(function (r) {
      (r.summary || []).forEach(function (line) { search += " " + line.toLowerCase(); });
    });
    return {
      state: state, label: label, tone: tone, detail: detail,
      count: rules.length, active: active.length, allow: allow, deny: deny,
      search: search
    };
  }

  function resultFor(key) {
    var tr = STATE.rowByKey.get(key);
    var rbacOn = false;
    if (tr && typeof window.__rbacLiveEffective === "function") rbacOn = !!window.__rbacLiveEffective(tr);
    else if (tr) rbacOn = tr.dataset.effective === "1";
    var s = abacSummary(key);
    if (!rbacOn) return { cls: "denied", icon: "bi-x-circle-fill", label: "Denied", tone: "rbac" };
    if (s.state === "deny") return { cls: "restricted", icon: "bi-slash-circle-fill", label: "Denied by condition", tone: "abac-deny" };
    if (s.state === "restricted") return { cls: "conditional", icon: "bi-shield-check", label: "Allowed if matched", tone: "abac-restrict" };
    return { cls: "allowed", icon: "bi-check-circle-fill", label: "Allowed", tone: "rbac" };
  }

  /* ---------------------------------------------- matrix badge rendering -- */
  function paintRowBadges() {
    STATE.rowByKey.forEach(function (tr, key) {
      var s = abacSummary(key);
      var badge = tr.querySelector("[data-abac-badge]");
      if (badge) {
        badge.className = "acc-badge acc-badge--" + s.tone;
        badge.innerHTML = '<i class="bi bi-dot" aria-hidden="true"></i><span>' + esc(s.label) + "</span>" +
          (s.detail ? ' <span class="text-muted fw-normal">· ' + esc(s.detail) + "</span>" : "");
        badge.setAttribute("title", s.label + (s.detail ? " · " + s.detail : ""));
      }
      var res = tr.querySelector("[data-result-badge]");
      if (res) {
        var r = resultFor(key);
        res.className = "acc-result acc-result--" + r.cls;
        res.innerHTML = '<i class="bi ' + r.icon + '" aria-hidden="true"></i>' + esc(r.label);
        res.setAttribute("title", "Final access after RBAC and ABAC");
      }
      tr.dataset.abacSearch = s.search;
      tr.dataset.abacState = s.state;
    });
    updateAbacCounters();
    if (typeof window.__rbacRerender === "function") window.__rbacRerender();
  }

  function updateAbacCounters() {
    var counters = (STATE.abac && STATE.abac.counters) || {};
    var map = {
      cntAbacRules: counters.active || 0,
      cntAbacAllow: counters.allow || 0,
      cntAbacDeny: counters.deny || 0,
      cntAbacConditions: counters.conditions || 0,
      cntAbacRestricted: counters.permissions_with_conditions || 0
    };
    Object.keys(map).forEach(function (id) {
      var el = $(id);
      if (el) el.textContent = String(map[id]);
    });
    var overview = $("accRoleSummaryAbac");
    if (overview) {
      overview.textContent = counters.active
        ? plural(counters.active, "active rule")
        : "No rules";
    }
    var resEl = $("accRoleSummaryEffective");
    if (resEl) {
      resEl.textContent = String((STATE.abac && STATE.abac.counters && STATE.abac.counters.permissions_with_conditions) || 0);
    }
  }

  /* ------------------------------------------------- ABAC matrix filters -- */
  var overviewFilter = "all";
  var abacFilter = "all";

  function overviewMatch(tr) {
    var key = tr.dataset.key;
    var s = abacSummary(key);
    var rbacOn = (typeof window.__rbacLiveEffective === "function")
      ? !!window.__rbacLiveEffective(tr)
      : tr.dataset.effective === "1";
    var staged = tr.querySelector(".rbac-state-label");
    if (staged && /\b(Allow|Deny)\b/.test(staged.textContent || "")) {
      rbacOn = (staged.textContent || "").indexOf("Allow") >= 0;
    }
    switch (overviewFilter) {
      case "effective": return rbacOn;
      case "custom": return tr.dataset.override === "allow" || tr.dataset.override === "deny";
      case "abac": return s.count > 0;
      case "denied": return !rbacOn || s.state === "deny";
      default: return true;
    }
  }

  function abacFilterMatch(tr) {
    var s = abacSummary(tr.dataset.key);
    switch (abacFilter) {
      case "has": return s.count > 0;
      case "none": return s.count === 0;
      case "allow": return s.allow > 0;
      case "deny": return s.deny > 0;
      case "restricted": return s.state === "restricted";
      default: return true;
    }
  }

  window.__rbacRowFilter = function (tr) {
    return overviewMatch(tr) && abacFilterMatch(tr);
  };
  window.__rbacRowHaystack = function (tr) {
    return (tr.dataset.abacSearch || "") + " " + abacSummary(tr.dataset.key).search;
  };

  /* ------------------------------------------------------------- drawer --- */
  function show(el, fallbackDisplay) {
    if (!el) return;
    if (window.bootstrap && window.bootstrap.Offcanvas) {
      window.bootstrap.Offcanvas.getOrCreateInstance(el).show();
    } else {
      el.classList.add("show");
      el.style.display = "block";
    }
  }
  function hide(el) {
    if (!el) return;
    if (window.bootstrap && window.bootstrap.Offcanvas) {
      window.bootstrap.Offcanvas.getOrCreateInstance(el).hide();
    } else {
      el.classList.remove("show");
      el.style.display = "none";
    }
  }
  function showModal(id) {
    var el = $(id);
    if (el && window.bootstrap && window.bootstrap.Modal) {
      window.bootstrap.Modal.getOrCreateInstance(el).show();
    }
  }
  function hideModal(id) {
    var el = $(id);
    if (el && window.bootstrap && window.bootstrap.Modal) {
      window.bootstrap.Modal.getOrCreateInstance(el).hide();
    }
  }

  function openDrawer(key) {
    var tr = STATE.rowByKey.get(key);
    if (!tr) return;
    STATE.currentKey = key;

    var title = $("accDrawerTitle");
    if (title) title.textContent = tr.dataset.label || key;
    var keyEl = $("accDrawerKey");
    if (keyEl) keyEl.textContent = key;

    setKv("accKvModule", (tr.dataset.module || "—").toUpperCase());
    setKv("accKvAction", (tr.dataset.action || "—").toUpperCase());
    setKv("accKvPermission", tr.dataset.label || key);
    setKv("accKvRole", tr.dataset.roleLabel || tr.dataset.roleKey || "No role assigned");
    setKv("accKvScope", tr.dataset.scope || "Global");

    var rbacStage = $("accDrawerRbacStage");
    if (rbacStage) {
      var on = (typeof window.__rbacLiveEffective === "function")
        ? !!window.__rbacLiveEffective(tr) : tr.dataset.effective === "1";
      rbacStage.innerHTML = stageHtml(
        "Role access",
        on,
        on ? "Role / override allows this permission." : "No role edge allows this permission.",
        []
      );
    }

    var overrideLabel = tr.dataset.override === "allow" ? "Custom Allow"
      : tr.dataset.override === "deny" ? "Custom Deny"
      : (tr.dataset.roleEffect ? "Inherited" : "Not Assigned");
    setKv("accKvOverride", overrideLabel);

    renderRuleList(key);
    renderDrawerPreview(key);
    show($("accDrawer"));
  }

  function setKv(id, value) {
    var el = $(id);
    if (el) el.textContent = value;
  }

  function stageHtml(label, ok, detail, conditions) {
    var cls = ok ? "success" : "danger";
    var icon = ok ? "bi-check-circle-fill" : "bi-x-circle-fill";
    var html = '<div class="acc-stage acc-stage--' + cls + '">' +
      '<i class="bi ' + icon + ' acc-stage__icon" aria-hidden="true"></i>' +
      '<div><div class="acc-stage__label">' + esc(label) + "</div>" +
      (detail ? '<div class="acc-stage__detail">' + esc(detail) + "</div>" : "") + "</div></div>";
    if (conditions && conditions.length) {
      html += '<ul class="acc-stage__cond">';
      conditions.forEach(function (c) {
        var ci = c.state === "pass" ? "bi-check-circle-fill bi-pass"
          : c.state === "fail" ? "bi-x-circle-fill bi-fail"
          : "bi-dash-circle bi-pending";
        html += "<li>" +
          '<i class="bi ' + ci + '" aria-hidden="true"></i>' +
          "<span>" + esc(c.label) + " — <b>" + esc(c.state_label) + "</b>" +
          (c.detail ? '<br><span class="text-muted">' + esc(c.detail) + "</span>" : "") +
          "</span></li>";
      });
      html += "</ul>";
    }
    return html;
  }

  function renderDrawerPreview(key) {
    var box = $("accDrawerPreview");
    if (!box) return;
    var s = abacSummary(key);
    var res = resultFor(key);
    var rbacOk = res.tone === "rbac" && res.cls !== "denied";
    var html = stageHtml("RBAC", rbacOk, "Role access decides the base decision.", []);
    if (s.count === 0) {
      html += stageHtml("ABAC", true, "No conditions — the RBAC answer is returned unchanged.", []);
    } else {
      html += stageHtml("ABAC", s.state !== "deny",
        s.state === "restricted"
          ? plural(s.active, "rule") + " evaluated against the record being acted on."
          : s.state === "deny"
            ? plural(s.deny, "deny rule") + " — a matching deny always wins."
            : "Conditions are switched off for now.", []);
    }
    html += stageHtml("Final access", res.cls !== "denied", res.label + ".", []);
    box.innerHTML = html;
  }

  /* ---------------------------------------------------------- rule list --- */
  function renderRuleList(key) {
    var box = $("accRuleList");
    if (!box) return;
    var rules = rulesFor(key);
    var addBtn = $("accAddRule");
    if (addBtn) addBtn.disabled = false;

    if (!rules.length) {
      box.innerHTML = '<div class="acc-empty"><i class="bi bi-shield-check" aria-hidden="true"></i> ' +
        "<div class=\"fw-semibold mt-1\">No conditions on this permission</div>" +
        '<div class="acc-hint">Access is decided by the role alone. Add a condition to restrict it.</div></div>';
      var cnt = $("accRuleCount");
      if (cnt) cnt.textContent = "0 conditions";
      return;
    }

    box.innerHTML = rules.map(function (r) {
      var on = !!r.is_active;
      var kindCls = r.effect === "deny" ? "deny" : "allow";
      var chipCls = on ? "" : " acc-rule--off";
      var lines = (r.summary && r.summary.length)
        ? r.summary.map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("")
        : "<li><i>No conditions — this rule never changes access</i></li>";
      return '<div class="acc-rule acc-rule--' + kindCls + chipCls + '" data-rule-id="' + r.id + '">' +
        '<div class="acc-rule__head">' +
        '<span class="acc-rule__effect acc-rule__effect--' + (r.effect === "deny" ? "deny" : "allow") + '">' +
        '<i class="bi ' + esc(r.effect_icon) + '" aria-hidden="true"></i>' + esc(r.effect_short) + "</span>" +
        '<span class="acc-rule__meta">Priority ' + esc(r.priority) + "</span>" +
        '<span class="acc-chip-logic">' + esc(r.logic_short) + "</span>" +
        '<span class="acc-rule__meta">' + esc(r.target ? r.target.label : "") + "</span>" +
        '<span class="acc-rule__meta">' + esc(r.seller_scope || "") + "</span>" +
        (on ? "" : '<span class="acc-badge acc-badge--disabled">Disabled</span>') +
        "</div>" +
        '<ul class="acc-rule__list">' + lines + "</ul>" +
        '<div class="acc-rule__actions">' +
        '<button type="button" class="btn btn-outline-primary btn-sm" data-abac-edit="' + r.id + '">' +
        '<i class="bi bi-pencil" aria-hidden="true"></i> Edit</button>' +
        '<button type="button" class="btn btn-outline-secondary btn-sm" data-abac-duplicate="' + r.id + '">' +
        '<i class="bi bi-files" aria-hidden="true"></i> Duplicate</button>' +
        '<button type="button" class="btn btn-outline-secondary btn-sm" data-abac-toggle="' + r.id + '" data-active="' +
        (on ? "1" : "0") + '" aria-pressed="' + (on ? "true" : "false") + '">' +
        '<i class="bi bi-toggle-' + (on ? "on" : "off") + '" aria-hidden="true"></i> ' + (on ? "ON" : "OFF") + "</button>" +
        '<button type="button" class="btn btn-outline-danger btn-sm" data-abac-delete="' + r.id + '">' +
        '<i class="bi bi-trash" aria-hidden="true"></i> Delete</button>' +
        "</div></div>";
    }).join("");

    var cnt = $("accRuleCount");
    if (cnt) {
      var total = rules.reduce(function (n, r) { return n + (r.condition_count || 0); }, 0);
      cnt.textContent = plural(rules.length, "rule") + " · " + plural(total, "condition");
    }
  }

  /* ------------------------------------------------------------ builder --- */
  var COND_TYPES = [
    { value: "compare", label: "Field comparison" },
    { value: "preset", label: "Ownership / branch preset" },
    { value: "relation", label: "Record vs my profile" },
    { value: "list", label: "One of a set of values" },
    { value: "time", label: "Time window" }
  ];

  function newCond() {
    var obj = firstObject();
    var o = objectDef(obj);
    var attr = o && o.attributes && o.attributes.length ? o.attributes[0] : null;
    return {
      type: "compare",
      object: obj,
      attribute: attr ? attr.value : "",
      operator: attr && attr.operators && attr.operators.length ? attr.operators[0].value : "equals",
      value: "",
      values: [],
      relation_target: (STATE.catalog.relation_targets[0] || {}).value || "branch_id",
      start: "",
      end: "",
      preset: (STATE.catalog.presets[0] || {}).value || "owner",
      negate: false
    };
  }

  function openBuilder(ruleId) {
    STATE.editRuleId = ruleId || null;
    STATE.conds = [];

    var rule = null;
    if (ruleId) {
      var existing = rulesFor(STATE.currentKey);
      for (var i = 0; i < existing.length; i++) if (existing[i].id === ruleId) rule = existing[i];
    }

    var elEffect = $("accBuilderEffect");
    var elLogic = $("accBuilderLogicAll");
    var elPriority = $("accBuilderPriority");
    var elTargetScope = $("accBuilderTargetScope");
    var elRole = $("accBuilderTargetRole");

    if (elEffect) {
      elEffect.innerHTML = (STATE.catalog.effects || []).map(function (e) {
        return '<option value="' + esc(e.value) + '"' + (rule && rule.effect === e.value ? " selected" : "") + ">" +
          esc(e.label) + "</option>";
      }).join("");
      var help = $("accBuilderEffectHelp");
      if (help) help.textContent = (rule && rule.effect === "deny")
        ? "Access is blocked whenever the listed conditions pass. A deny always wins."
        : "Access is granted only while every listed condition passes.";
      elEffect.onchange = function () {
        var found = (STATE.catalog.effects || []).filter(function (e) { return e.value === elEffect.value; })[0];
        if (help) help.textContent = found ? found.help : "";
      };
    }
    if (elPriority) elPriority.value = rule ? rule.priority : 100;
    if (elLogic) elLogic.checked = !rule || rule.logic !== "any";
    var anyLogic = $("accBuilderLogicAny");
    if (anyLogic) anyLogic.checked = !!rule && rule.logic === "any";

    if (elTargetScope) {
      var scope = "user", roleKey = "";
      if (rule) {
        if (rule.target && rule.target.scope === "role") {
          scope = "role";
        } else if (rule.target && rule.target.scope === "company") {
          scope = "company";
        }
      }
      elTargetScope.value = scope;
      syncTargetRoleVisibility();
      if (elRole) {
        elRole.innerHTML = '<option value="">Choose a role…</option>' + ((STATE.abac.roles) || []).map(function (r) {
          return '<option value="' + esc(r.key) + '">' + esc(r.label) + "</option>";
        }).join("");
      }
    }

    if (rule) {
      STATE.conds = (rule.conditions || []).map(function (c) {
        var copy = JSON.parse(JSON.stringify(c));
        if (!copy.object && copy.attribute) copy.object = guessObjectFor(copy.attribute);
        return copy;
      });
    }
    if (!STATE.conds.length) STATE.conds = [newCond()];

    var title = $("accBuilderTitle");
    if (title) title.textContent = rule ? ("Edit rule — " + rule.permission_label) : ("New condition — " + (STATE.rowByKey.get(STATE.currentKey) || { dataset: {} }).dataset.label || "");
    renderConditions();

    var perms = (STATE.abac.rules && STATE.currentKey) ? STATE.currentKey : "";
    var permNote = $("accBuilderPermission");
    if (permNote) {
      var tr = STATE.rowByKey.get(STATE.currentKey);
      permNote.textContent = tr ? (tr.dataset.label + "  (" + tr.dataset.key + ")") : perms;
    }

    hide($("accDrawer"));
    showModal("accBuilderModal");
  }

  function syncTargetRoleVisibility() {
    var scope = $("accBuilderTargetScope");
    var roleWrap = $("accBuilderTargetRoleWrap");
    if (!scope || !roleWrap) return;
    roleWrap.style.display = scope.value === "role" ? "" : "none";
  }

  function renderConditions() {
    var box = $("accCondList");
    if (!box) return;
    if (!STATE.conds.length) STATE.conds = [newCond()];
    box.innerHTML = STATE.conds.map(function (c, i) {
      return '<div class="acc-cond" data-cond-index="' + i + '">' +
        '<div class="d-flex justify-content-between align-items-center gap-2 mb-1">' +
        '<span class="acc-f-label mb-0">' + (i === 0 ? "IF" : "AND") + " — condition " + (i + 1) + "</span>" +
        '<div class="d-flex align-items-center gap-2">' +
        '<label class="form-check form-switch mb-0 acc-hint">' +
        '<input class="form-check-input acc-negate" type="checkbox"' + (c.negate ? " checked" : "") +
        ' aria-label="Negate condition ' + (i + 1) + '"> Not</label>' +
        (STATE.conds.length > 1
          ? '<button type="button" class="btn btn-outline-danger btn-sm acc-cond-del" aria-label="Remove condition ' + (i + 1) + '">' +
            '<i class="bi bi-x-lg" aria-hidden="true"></i></button>'
          : "") +
        "</div></div>" +
        '<div class="acc-cond__grid">' + condControls(c, i) + "</div>" +
        '<div class="acc-cond__preview" data-cond-preview>' + esc(previewText(c)) + "</div>" +
        "</div>";
    }).join("");

    var joiner = $("accJoiner");
    if (joiner) {
      var any = $("accBuilderLogicAny");
      joiner.textContent = any && any.checked ? "OR — at least one condition above must pass" : "AND — every condition above must pass";
    }
    var count = $("accCondCount");
    if (count) count.textContent = plural(STATE.conds.length, "condition");
  }

  function condControls(c, i) {
    var typeSel = '<div class="acc-f-full">' +
      '<label class="acc-f-label" for="accCondType' + i + '">Condition type</label>' +
      '<select class="form-select form-select-sm acc-cond-type" id="accCondType' + i + '">' +
      COND_TYPES.map(function (t) {
        return '<option value="' + t.value + '"' + (c.type === t.value ? " selected" : "") + ">" + esc(t.label) + "</option>";
      }).join("") + "</select></div>";

    if (c.type === "preset") {
      var opts = (STATE.catalog.presets || []).map(function (p) {
        return '<option value="' + esc(p.value) + '"' + (c.preset === p.value ? " selected" : "") + ">" +
          esc(p.label) + " — " + esc(p.condition_label) + "</option>";
      }).join("");
      return typeSel + '<div class="acc-f-full">' +
        '<label class="acc-f-label" for="accCondPreset' + i + '">Preset</label>' +
        '<select class="form-select form-select-sm acc-cond-preset" id="accCondPreset' + i + '">' + opts + "</select>" +
        '<div class="form-text">' + esc((presetHelp(c.preset))) + "</div></div>";
    }

    if (c.type === "time") {
      return typeSel +
        '<div class="acc-f-attr"><label class="acc-f-label" for="accCondStart' + i + '">From</label>' +
        '<input class="form-control form-control-sm acc-cond-start" id="accCondStart' + i +
        '" type="date" value="' + esc(c.start || "") + '"></div>' +
        '<div class="acc-f-value"><label class="acc-f-label" for="accCondEnd' + i + '">To</label>' +
        '<input class="form-control form-control-sm acc-cond-end" id="accCondEnd' + i +
        '" type="date" value="' + esc(c.end || "") + '"></div>';
    }

    var objOpts = objects().map(function (o) {
      return '<option value="' + esc(o.value) + '"' + (c.object === o.value ? " selected" : "") + ">" + esc(o.label) + "</option>";
    }).join("");

    var objDef = objectDef(c.object);
    var attrOpts = ((objDef && objDef.attributes) || []).map(function (a) {
      return '<option value="' + esc(a.value) + '"' + (c.attribute === a.value ? " selected" : "") + ">" +
        esc(a.label) + "</option>";
    }).join("");

    var head = typeSel +
      '<div class="acc-f-object"><label class="acc-f-label" for="accCondObj' + i + '">Object</label>' +
      '<select class="form-select form-select-sm acc-cond-object" id="accCondObj' + i + '">' + objOpts + "</select></div>" +
      '<div class="acc-f-attr"><label class="acc-f-label" for="accCondAttr' + i + '">Attribute</label>' +
      '<select class="form-select form-select-sm acc-cond-attr" id="accCondAttr' + i + '">' + attrOpts + "</select></div>";

    if (c.type === "relation") {
      var relOpts = (STATE.catalog.relation_targets || []).map(function (r) {
        return '<option value="' + esc(r.value) + '"' + (c.relation_target === r.value ? " selected" : "") + ">" +
          esc(r.label) + "</option>";
      }).join("");
      return head +
        '<div class="acc-f-operator"><label class="acc-f-label" for="accCondRel' + i + '">Comparison</label>' +
        '<select class="form-select form-select-sm acc-cond-operator" id="accCondRel' + i + '">' +
        '<option value="equals"' + (c.operator !== "not_equals" ? " selected" : "") + ">Equals my value</option>" +
        '<option value="not_equals"' + (c.operator === "not_equals" ? " selected" : "") + ">Does not equal my value</option>" +
        "</select></div>" +
        '<div class="acc-f-value"><label class="acc-f-label" for="accCondRelTarget' + i + '">Compare with</label>' +
        '<select class="form-select form-select-sm acc-cond-reltarget" id="accCondRelTarget' + i + '">' + relOpts + "</select>" +
        '<div class="form-text">Compares the record to the selected user attribute.</div></div>';
    }

    var attr = attributeDef(c.object, c.attribute);
    var ops = (attr && attr.operators) || [];
    if (c.type === "list" && ops.length) {
      var listOps = ops.filter(function (o) { return o.group === "list"; });
      if (listOps.length) ops = listOps;
    }
    var opOpts = ops.map(function (o) {
      return '<option value="' + esc(o.value) + '"' + (c.operator === o.value ? " selected" : "") + ">" +
        esc(o.label) + "</option>";
    }).join("");

    return head +
      '<div class="acc-f-operator"><label class="acc-f-label" for="accCondOp' + i + '">Operator</label>' +
      '<select class="form-select form-select-sm acc-cond-operator" id="accCondOp' + i + '">' + opOpts + "</select></div>" +
      valueControl(c, i, attr);
  }

  function presetHelp(value) {
    var p = (STATE.catalog.presets || []).filter(function (x) { return x.value === value; })[0];
    return p ? p.help : "";
  }

  function valueControl(c, i, attr) {
    var kind = (attr && attr.kind) || "text";
    var lbl = 'for="accCondVal' + i + '"';
    if (c.type === "list") {
      if (kind === "choice") {
        var multi = (attr.choices || []).map(function (ch) {
          var sel = (c.values || []).some(function (v) { return String(v.value) === String(ch.value); });
          return '<option value="' + esc(ch.value) + '"' + (sel ? " selected" : "") + ">" + esc(ch.label) + "</option>";
        }).join("");
        return '<div class="acc-f-value"><label class="acc-f-label" ' + lbl + ">Values (Ctrl / Cmd to pick several)</label>" +
          '<select class="form-select form-select-sm acc-cond-multi" id="accCondVal' + i + '" multiple size="4">' + multi + "</select></div>";
      }
      var chips = (c.values || []).map(function (v, idx) {
        return '<span class="acc-chip">' + esc(v.label || v.value) +
          '<button type="button" class="acc-chip-del" data-chip-index="' + idx +
          '" aria-label="Remove ' + esc(v.label || v.value) + '">&times;</button></span>';
      }).join("");
      return '<div class="acc-f-value"><span class="acc-f-label">Values</span>' +
        '<div class="acc-chips" data-chips>' + (chips || '<span class="acc-hint">No value added yet.</span>') + "</div>" +
        '<div class="d-flex gap-1 mt-1">' +
        '<input class="form-control form-control-sm acc-cond-item" id="accCondVal' + i + '" placeholder="Add a value">' +
        '<button type="button" class="btn btn-outline-secondary btn-sm acc-chip-add">Add</button></div></div>';
    }

    if (kind === "currency") {
      return '<div class="acc-f-value"><label class="acc-f-label" ' + lbl + ">Amount</label>" +
        '<div class="acc-money"><span class="acc-money__sym">' + esc((attr && attr.currency) || "₹") + "</span>" +
        '<input class="form-control form-control-sm acc-cond-value" id="accCondVal' + i +
        '" type="number" min="0" step="1" inputmode="numeric" value="' + esc(c.value === undefined ? "" : c.value) +
        '" placeholder="50000"></div></div>';
    }
    if (kind === "number") {
      return '<div class="acc-f-value"><label class="acc-f-label" ' + lbl + ">Value</label>" +
        '<input class="form-control form-control-sm acc-cond-value" id="accCondVal' + i +
        '" type="number" step="1" value="' + esc(c.value === undefined ? "" : c.value) + '"></div>';
    }
    if (kind === "choice") {
      var sel = (attr.choices || []).map(function (ch) {
        return '<option value="' + esc(ch.value) + '"' + (String(c.value) === String(ch.value) ? " selected" : "") + ">" +
          esc(ch.label) + "</option>";
      }).join("");
      return '<div class="acc-f-value"><label class="acc-f-label" ' + lbl + ">Value</label>" +
        '<select class="form-select form-select-sm acc-cond-value-select" id="accCondVal' + i + '">' +
        '<option value="">Choose…</option>' + sel + "</select></div>";
    }
    if (kind === "date") {
      return '<div class="acc-f-value"><label class="acc-f-label" ' + lbl + ">Date</label>" +
        '<input class="form-control form-control-sm acc-cond-value" id="accCondVal' + i +
        '" type="date" value="' + esc(c.value === undefined ? "" : c.value) + '"></div>';
    }
    if (kind === "user" || kind === "branch" || kind === "record") {
      var mineLabel = kind === "user" ? "Current user (me)"
        : kind === "branch" ? "My branch" : "My company";
      var mineValue = kind === "user" ? "__current_user__" : (kind === "branch" ? "__my_branch__" : "__my_company__");
      var current = String(c.value === undefined ? "" : c.value);
      return '<div class="acc-f-value"><span class="acc-f-label">Value</span>' +
        '<div class="d-flex gap-1">' +
        '<select class="form-select form-select-sm acc-cond-value-select acc-cond-special">' +
        '<option value="">Specific id…</option>' +
        '<option value="' + esc(mineValue) + '"' + (current === mineValue ? " selected" : "") + ">" + esc(mineLabel) + "</option>" +
        '<option value="__none__"' + (current === "-1" ? " selected" : "") + ">Nobody</option>" +
        "</select>" +
        '<input class="form-control form-control-sm acc-cond-value" id="accCondVal' + i +
        '" type="number" step="1" placeholder="id" value="' +
        (current && current.indexOf("__") !== 0 ? esc(current) : "") +
        '"' + (current.indexOf("__") === 0 ? " disabled" : "") + "></div></div>";
    }
    return '<div class="acc-f-value"><label class="acc-f-label" ' + lbl + ">Value</label>" +
      '<input class="form-control form-control-sm acc-cond-value" id="accCondVal' + i +
      '" type="text" value="' + esc(c.value === undefined ? "" : c.value) + '"></div>';
  }

  /* "50000" -> "50,000" so the live preview matches what the server will store
     and what the rule list will show. */
  function group(v) {
    var n = Number(String(v).replace(/[^0-9.\-]/g, ""));
    if (!isFinite(n)) return String(v);
    return n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  }

  function previewText(c) {
    var neg = c.negate ? "NOT " : "";
    if (c.type === "preset") {
      var p = (STATE.catalog.presets || []).filter(function (x) { return x.value === c.preset; })[0];
      return neg + (p ? p.condition_label : "Preset");
    }
    if (c.type === "time") {
      return neg + "Between " + (c.start || "…") + " and " + (c.end || "…");
    }
    var obj = objectDef(c.object);
    var attr = attributeDef(c.object, c.attribute);
    var objLabel = obj ? obj.label : (c.object || "—");
    var attrLabel = attr ? attr.label : (c.attribute || "—");
    if (c.type === "relation") {
      var t = (STATE.catalog.relation_targets || []).filter(function (x) { return x.value === c.relation_target; })[0];
      return neg + objLabel + " · " + attrLabel + (c.operator === "not_equals" ? " ≠ " : " = ") + (t ? t.label : "my value");
    }
    var opLabel = "=";
    (attr && attr.operators || []).forEach(function (o) { if (o.value === c.operator) opLabel = o.symbol || o.label; });
    var val;
    if (c.type === "list") {
      val = (c.values || []).map(function (v) { return v.label || v.value; }).join(", ") || "…";
    } else {
      val = c.value === undefined || c.value === "" ? "…" : c.value;
      if (attr && attr.kind === "currency") val = (attr.currency || "₹") + " " + group(val);
      else if (attr && attr.kind === "number") val = group(val);
      else if (attr && attr.choices) {
        var ch = attr.choices.filter(function (x) { return String(x.value) === String(c.value); })[0];
        if (ch) val = ch.label;
      }
    }
    return neg + objLabel + " · " + attrLabel + " " + opLabel + " " + val;
  }

  function readCond(node, index) {
    var c = STATE.conds[index];
    if (!c) return null;
    var get = function (sel) { return node.querySelector(sel); };
    var typeEl = get(".acc-cond-type");
    if (typeEl) c.type = typeEl.value;
    c.negate = !!(get(".acc-negate") && get(".acc-negate").checked);

    if (c.type === "preset") {
      var pe = get(".acc-cond-preset");
      if (pe) c.preset = pe.value;
      return c;
    }
    if (c.type === "time") {
      var se = get(".acc-cond-start"), ee = get(".acc-cond-end");
      if (se) c.start = se.value;
      if (ee) c.end = ee.value;
      return c;
    }
    var oe = get(".acc-cond-object");
    if (oe) c.object = oe.value;
    var ae = get(".acc-cond-attr");
    if (ae) c.attribute = ae.value;
    var rt = get(".acc-cond-reltarget");
    if (rt) c.relation_target = rt.value;
    var ope = get(".acc-cond-operator");
    if (ope) c.operator = ope.value;

    var attr = attributeDef(c.object, c.attribute);
    var special = get(".acc-cond-special");
    var valueEl = get(".acc-cond-value");
    var valueSel = get(".acc-cond-value-select");
    var multi = get(".acc-cond-multi");

    if (c.type === "list") {
      if (multi) {
        c.values = Array.prototype.slice.call(multi.selectedOptions).map(function (o) {
          return { value: o.value, label: o.textContent };
        });
      } else if (Array.isArray(c.values)) {
        /* chips kept in state */
      }
      return c;
    }
    if (special) {
      if (special.value === "__none__") c.value = "-1";
      else if (special.value) c.value = special.value;
      else if (valueEl) c.value = valueEl.value;
    } else if (valueSel) {
      c.value = valueSel.value;
    } else if (valueEl) {
      c.value = valueEl.value;
    }
    return c;
  }

  function collectConditions() {
    var nodes = document.querySelectorAll("#accCondList [data-cond-index]");
    var out = [];
    Array.prototype.slice.call(nodes).forEach(function (node) {
      var c = readCond(node, parseInt(node.dataset.condIndex, 10));
      if (!c) return;
      if (c.type === "list") {
        if (!c.values || !c.values.length) return;
        out.push({
          type: "list", object: c.object, attribute: c.attribute, operator: c.operator,
          values: c.values.map(function (v) { return v.value; }), negate: !!c.negate
        });
        return;
      }
      if (c.type === "preset") {
        out.push({ type: "preset", preset: c.preset, negate: !!c.negate });
        return;
      }
      if (c.type === "time") {
        if (!c.start || !c.end) return;
        out.push({ type: "time", start: c.start, end: c.end, negate: !!c.negate });
        return;
      }
      if (c.type === "relation") {
        out.push({
          type: "relation", object: c.object, attribute: c.attribute,
          relation_target: c.relation_target, operator: c.operator || "equals", negate: !!c.negate
        });
        return;
      }
      out.push({
        type: "compare", object: c.object, attribute: c.attribute,
        operator: c.operator, value: c.value, negate: !!c.negate
      });
    });
    return out;
  }

  function saveRule() {
    if (!STATE.currentKey) return;
    var conditions = collectConditions();
    if (!conditions.length) {
      flash("warning", "Add at least one condition before saving.");
      return;
    }
    var scope = ($("accBuilderTargetScope") || {}).value || "user";
    var roleKey = (($("accBuilderTargetRole") || {}).value) || "";
    var anyLogic = $("accBuilderLogicAny");
    var body = {
      effect: (($("accBuilderEffect") || {}).value) || "allow",
      logic: anyLogic && anyLogic.checked ? "any" : "all",
      priority: parseInt((($("accBuilderPriority") || {}).value) || "100", 10),
      target: { scope: scope, role_key: scope === "role" ? roleKey : "" },
      conditions: conditions
    };
    var btn = $("accBuilderSave");
    if (btn) btn.disabled = true;
    var p;
    if (STATE.editRuleId) {
      body.rule_id = STATE.editRuleId;
      p = post(URLS.update, body);
    } else {
      body.permission = STATE.currentKey;
      p = post(URLS.create, body);
    }
    p.then(function (r) {
      if (btn) btn.disabled = false;
      if (!r.ok || !r.data.success) {
        var msg = (r.data && r.data.errors && r.data.errors.length)
          ? r.data.errors.slice(1).join(" ") : ((r.data && r.data.message) || "Unknown error");
        flash("danger", "Not saved: " + msg);
        return;
      }
      applyAbacPayload(r.data.abac);
      hideModal("accBuilderModal");
      renderRuleList(STATE.currentKey);
      renderDrawerPreview(STATE.currentKey);
      show($("accDrawer"));
      flash("success", r.data.message || "Condition saved.");
    });
  }

  /* --------------------------------------------------- list interactions -- */
  function ruleAction(btn) {
    var id = btn.dataset.abacEdit || btn.dataset.abacDuplicate || btn.dataset.abacToggle || btn.dataset.abacDelete;
    if (!id) return;
    var rid = parseInt(id, 10);

    if (btn.dataset.abacEdit) { openBuilder(rid); return; }

    if (btn.dataset.abacDuplicate) {
      btn.disabled = true;
      post(URLS.duplicate, { rule_id: rid }).then(function (r) {
        btn.disabled = false;
        if (!r.ok || !r.data.success) { flash("danger", r.data.message || "Could not copy the rule."); return; }
        var draft = r.data.draft || {};
        hide($("accDrawer"));
        STATE.editRuleId = null;
        STATE.conds = (draft.conditions || []).map(function (c) {
          var copy = JSON.parse(JSON.stringify(c));
          if (!copy.object && copy.attribute) copy.object = guessObjectFor(copy.attribute);
          return copy;
        });
        if (!STATE.conds.length) STATE.conds = [newCond()];
        var anyLogic = $("accBuilderLogicAny");
        if (anyLogic) anyLogic.checked = draft.logic === "any";
        var allLogic = $("accBuilderLogicAll");
        if (allLogic) allLogic.checked = draft.logic !== "any";
        var prio = $("accBuilderPriority");
        if (prio) prio.value = draft.priority || 100;
        var eff = $("accBuilderEffect");
        if (eff) eff.value = draft.effect || "allow";
        renderConditions();
        var t = $("accBuilderTitle");
        if (t) t.textContent = "Duplicate of rule #" + rid + " — not saved yet";
        showModal("accBuilderModal");
        flash("info", "Draft copied. Nothing was saved until you press “Save Rule”.");
      });
      return;
    }

    if (btn.dataset.abacToggle) {
      var next = btn.dataset.active !== "1";
      btn.disabled = true;
      post(URLS.update, { rule_id: rid, is_active: next }).then(function (r) {
        btn.disabled = false;
        if (!r.ok || !r.data.success) { flash("danger", r.data.message || "Could not change the rule."); return; }
        applyAbacPayload(r.data.abac);
        renderRuleList(STATE.currentKey);
        renderDrawerPreview(STATE.currentKey);
        flash("success", r.data.message);
      });
      return;
    }

    if (btn.dataset.abacDelete) {
      if (!window.confirm("Delete this condition? Access for this permission changes immediately.")) return;
      btn.disabled = true;
      post(URLS.remove, { rule_id: rid }).then(function (r) {
        btn.disabled = false;
        if (!r.ok || !r.data.success) { flash("danger", r.data.message || "Could not delete the rule."); return; }
        applyAbacPayload(r.data.abac);
        renderRuleList(STATE.currentKey);
        renderDrawerPreview(STATE.currentKey);
        flash("success", r.data.message);
      });
    }
  }

  function guessObjectFor(attribute) {
    var list = objects();
    for (var i = 0; i < list.length; i++) {
      if (attributeDef(list[i].value, attribute)) return list[i].value;
    }
    return firstObject();
  }

  function applyAbacPayload(payload) {
    if (!payload || typeof payload !== "object") return;
    STATE.abac = payload;
    if (payload.catalog) STATE.catalog = payload.catalog;
    paintRowBadges();
  }

  /* -------------------------------------------------------- test access --- */
  function openTest(key) {
    STATE.currentKey = key;
    var fields = (STATE.abac.context && STATE.abac.context.fields) || [];
    var box = $("accTestFields");
    if (box) {
      box.innerHTML = fields.map(function (f) {
        var id = "accTest_" + f.key;
        if (f.kind === "choice") {
          var opts = (f.choices || []).map(function (c) {
            return '<option value="' + esc(c.value) + '">' + esc(c.label) + "</option>";
          }).join("");
          return '<div><label class="acc-f-label" for="' + id + '">' + esc(f.label) + "</label>" +
            '<select class="form-select form-select-sm" id="' + id + '" data-test-key="' + esc(f.key) + '">' +
            '<option value="">Not set</option>' + opts + "</select>" +
            (f.help ? '<div class="form-text">' + esc(f.help) + "</div>" : "") + "</div>";
        }
        if (f.kind === "owner") {
          var oc = (f.choices || []).map(function (c) {
            return '<option value="' + esc(c.value) + '">' + esc(c.label) + "</option>";
          }).join("");
          return '<div><label class="acc-f-label" for="' + id + '">' + esc(f.label) + "</label>" +
            '<select class="form-select form-select-sm" id="' + id + '" data-test-key="' + esc(f.key) + '">' +
            oc + "</select></div>";
        }
        var pre = f.kind === "currency" ? '<span class="acc-money__sym">₹</span>' : "";
        var inputCls = f.kind === "number" ? ' type="number" step="1"' : ' type="text"';
        return '<div><label class="acc-f-label" for="' + id + '">' + esc(f.label) + "</label>" +
          (pre
            ? '<div class="acc-money">' + pre + '<input class="form-control form-control-sm" id="' + id +
              '" data-test-key="' + esc(f.key) + '" inputmode="numeric"></div>'
            : '<input class="form-control form-control-sm" id="' + id + '" data-test-key="' + esc(f.key) + '"' + inputCls + ">") +
          (f.help ? '<div class="form-text">' + esc(f.help) + "</div>" : "") + "</div>";
      }).join("");
    }
    var perm = $("accTestPermission");
    var tr = STATE.rowByKey.get(key);
    if (perm) perm.textContent = tr ? (tr.dataset.label + "  (" + tr.dataset.key + ")") : key;
    $("accTestOut").innerHTML = "";
    showModal("accTestModal");
  }

  function runTest() {
    var context = {};
    Array.prototype.slice.call(document.querySelectorAll("#accTestFields [data-test-key]")).forEach(function (el) {
      var v = (el.value || "").trim();
      if (v) context[el.dataset.testKey] = v;
    });
    STATE.testContext = context;
    var out = $("accTestOut");
    if (out) out.innerHTML = '<div class="acc-hint"><span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Evaluating with the ABAC engine…</div>';
    var btn = $("accTestRun");
    if (btn) btn.disabled = true;
    post(URLS.test, { permission: STATE.currentKey, context: context }).then(function (r) {
      if (btn) btn.disabled = false;
      if (!r.ok || !r.data.success) {
        if (out) out.innerHTML = '<div class="alert alert-danger py-2 small mb-0">' +
          esc((r.data && r.data.message) || "The test could not be evaluated.") + "</div>";
        return;
      }
      renderTestResult(r.data.result, out);
    });
  }

  function renderTestResult(result, out) {
    if (!out || !result) return;
    var stages = result.stages || {};
    var rbac = stages.rbac || {};
    var abac = stages.abac || {};
    var final = result.final || {};
    var html = '<div class="acc-test-out">';
    html += stageHtml("RBAC", !!rbac.allowed, rbac.summary || "", []);
    var conds = [];
    (abac.rules || []).forEach(function (rule) {
      (rule.conditions || []).forEach(function (c) {
        conds.push({ label: rule.effect_short + " · " + c.label, state: c.state, state_label: c.state_label, detail: c.detail });
      });
    });
    html += stageHtml("ABAC", abac.stage && abac.stage.allowed, abac.summary || "No conditions apply.", conds);
    html += stageHtml("Final access", !!final.allowed, final.allowed ? "Access is granted." : "Access is blocked.", []);
    html += '<div class="acc-hint mt-2"><i class="bi bi-info-circle" aria-hidden="true"></i> ' +
      "Evaluated by the real ABAC engine on the server — no rules are re-implemented in the browser.</div>";
    html += "</div>";
    out.innerHTML = html;
  }

  /* -------------------------------------------------------------- "why" --- */
  function explainFor(key) {
    var box = $("rbacWhyAbac");
    if (box) box.innerHTML = '<div class="acc-hint"><span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Loading…</div>';
    var url = URLS.explain + "?permission=" + encodeURIComponent(key);
    if (STATE.testContext && Object.keys(STATE.testContext).length) {
      url += "&ctx=" + encodeURIComponent(JSON.stringify(STATE.testContext));
    }
    getJson(url).then(function (r) {
      if (!box) return;
      if (!r.success || !r.result) {
        box.innerHTML = '<div class="alert alert-warning py-2 small mb-0">' +
          esc((r && r.message) || "No explanation available.") + "</div>";
        return;
      }
      var res = r.result;
      var stages = res.stages || {};
      var abac = stages.abac || {};
      var html = "";
      // The plain-language question first: "Why is this allowed / denied?"
      if (res.headline) {
        html += '<p class="fw-semibold mb-2">' +
          '<i class="bi ' + (res.final && res.final.allowed ? "bi-check-circle-fill text-success" : "bi-x-circle-fill text-danger") +
          '" aria-hidden="true"></i> ' + esc(res.headline) + "</p>";
      }
      if (!stages.rbac) {
        html += '<p class="mb-1">RBAC allows this permission, so the conditions below decide access.</p>';
      } else if (!stages.rbac.allowed) {
        html += "<p class=\"mb-1\">Role access is already denied, so the conditions are never reached.</p>";
      } else if (!abac.has_rules) {
        html += '<p class="mb-1">No ABAC rule applies, so the RBAC answer is returned unchanged.</p>';
      } else {
        (abac.rules || []).forEach(function (rule) {
          html += '<div class="acc-rule acc-rule--' + (rule.effect === "deny" ? "deny" : "allow") + '">' +
            '<div class="acc-rule__head">' +
            '<span class="acc-rule__effect acc-rule__effect--' + (rule.effect === "deny" ? "deny" : "allow") + '">' +
            esc(rule.effect_short) + "</span>" +
            '<span class="acc-rule__meta">Priority ' + esc(rule.priority) + "</span>" +
            '<span class="acc-chip-logic">' + esc(rule.logic_short) + "</span>" +
            (rule.decided ? '<span class="acc-badge acc-badge--allow">Decided here</span>' : "") +
            "</div><ul class=\"acc-rule__list\">";
          (rule.conditions || []).forEach(function (c) {
            var ci = c.state === "pass" ? "bi-check-circle-fill" : c.state === "fail" ? "bi-x-circle-fill" : "bi-dash-circle";
            html += "<li><i class=\"bi " + ci + " " +
              (c.state === "pass" ? "bi-pass" : c.state === "fail" ? "bi-fail" : "bi-pending") +
              '" aria-hidden="true"></i><span>' + esc(c.label) + " — <b>" + esc(c.state_label) + "</b>" +
              (c.detail ? '<br><span class="text-muted">' + esc(c.detail) + "</span>" : "") + "</span></li>";
          });
          html += "</ul></div>";
        });
      }
      html += '<div class="mt-2">' + stageHtml("Final result", !!res.final.allowed, res.final.allowed ? "Access is granted." : "Access is blocked.", []) + "</div>";
      box.innerHTML = html;
    });
  }

  /* ------------------------------------------------------------- filters -- */
  function wireFilters() {
    Array.prototype.slice.call(document.querySelectorAll('input[name="accOverview"]')).forEach(function (input) {
      input.addEventListener("change", function () {
        overviewFilter = input.value;
        if (typeof window.__rbacRerender === "function") window.__rbacRerender();
      });
    });
    var sel = $("rbacAbacFilter");
    if (sel) {
      sel.addEventListener("change", function () {
        abacFilter = sel.value;
        if (typeof window.__rbacRerender === "function") window.__rbacRerender();
      });
    }
    var bulk = $("accAbacBulk");
    var bulkNote = $("accAbacBulkNote");
    function syncBulk() {
      var n = document.querySelectorAll("#rbacTbody .rbac-row-check:checked").length;
      var safe = n === 1;
      if (bulk) {
        bulk.disabled = !safe;
        bulk.setAttribute("aria-disabled", safe ? "false" : "true");
      }
      if (bulkNote) {
        bulkNote.textContent = safe
          ? "Adds a condition to the single selected permission."
          : (n === 0
            ? "Select exactly one permission to add a condition."
            : "ABAC bulk editing is not available for this selection. Open each permission's Details to add conditions.");
      }
    }
    card.addEventListener("change", function (e) {
      if (e.target.closest(".rbac-row-check")) syncBulk();
    });
    if (bulk) {
      bulk.addEventListener("click", function () {
        var checked = document.querySelectorAll("#rbacTbody .rbac-row-check:checked");
        if (checked.length !== 1) return;
        var tr = checked[0].closest("tr[data-rbac-row]");
        if (tr) openDrawer(tr.dataset.key);
      });
    }
    syncBulk();
  }

  /* -------------------------------------------------------------- events -- */
  /* One delegated listener on the card (the drawer and builder live inside it)
     covers the matrix rows, the drawer footer and the rule list. */
  card.addEventListener("click", function (e) {
    var open = e.target.closest("[data-acc-open]");
    if (open) { openDrawer(open.dataset.accOpen); return; }
    var why = e.target.closest(".rbac-why");
    if (why) { explainFor(why.dataset.key); return; }
    var any = e.target.closest("[data-abac-edit],[data-abac-duplicate],[data-abac-toggle],[data-abac-delete]");
    if (any) { ruleAction(any); }
  });

  var drawer = $("accDrawer");
  if (drawer) {
    drawer.addEventListener("click", function (e) {
      var edit = e.target.closest("[data-acc-edit-rules]");
      if (edit) { openBuilder(null); return; }
      var add = e.target.closest("[data-acc-add-condition]");
      if (add) { openBuilder(null); return; }
      var why = e.target.closest("[data-acc-why]");
      if (why) {
        explainFor(STATE.currentKey);
        var keyEl = $("rbacWhyKey");
        if (keyEl) keyEl.textContent = STATE.currentKey;
        var body = $("rbacWhyBody");
        var tr = STATE.rowByKey.get(STATE.currentKey);
        if (body && tr) {
          body.innerHTML = [
            ["Permission", "<code>" + esc(tr.dataset.key) + "</code>"],
            ["Role", esc(tr.dataset.roleLabel || tr.dataset.roleKey || "None")],
            ["Role Effect", tr.dataset.roleEffect ? esc(tr.dataset.roleEffect.toUpperCase()) : "NONE"],
            ["User Override", esc(tr.dataset.override === "none" ? "NONE" : tr.dataset.override.toUpperCase())],
            ["Effective", resultFor(STATE.currentKey).cls !== "denied" ? "ALLOW" : "DENY"],
            ["Scope", esc(tr.dataset.scope || "Global")]
          ].map(function (r) {
            return '<dt class="col-sm-4 text-muted">' + r[0] + "</dt><dd class='col-sm-8'>" + r[1] + "</dd>";
          }).join("");
        }
        showModal("rbacWhyModal");
        return;
      }
      var test = e.target.closest("[data-acc-test]");
      if (test) { openTest(STATE.currentKey); }
    });
  }

  var condList = $("accCondList");
  if (condList) {
    condList.addEventListener("change", function (e) {
      var node = e.target.closest("[data-cond-index]");
      if (!node) return;
      var idx = parseInt(node.dataset.condIndex, 10);
      readCond(node, idx);
      renderConditions();
    });
    condList.addEventListener("input", function (e) {
      if (!e.target.classList.contains("acc-cond-value")) return;
      var node = e.target.closest("[data-cond-index]");
      if (!node) return;
      var idx = parseInt(node.dataset.condIndex, 10);
      STATE.conds[idx] = readCond(node, idx);
      var pv = node.querySelector("[data-cond-preview]");
      if (pv) pv.textContent = previewText(STATE.conds[idx]);
    });
    condList.addEventListener("click", function (e) {
      var del = e.target.closest(".acc-cond-del");
      if (del) {
        var node = del.closest("[data-cond-index]");
        STATE.conds.splice(parseInt(node.dataset.condIndex, 10), 1);
        renderConditions();
        return;
      }
      var add = e.target.closest(".acc-chip-add");
      if (add) {
        var n2 = add.closest("[data-cond-index]");
        var i2 = parseInt(n2.dataset.condIndex, 10);
        var input = n2.querySelector(".acc-cond-item");
        var v = (input.value || "").trim();
        if (!v) return;
        STATE.conds[i2] = readCond(n2, i2);
        if (!Array.isArray(STATE.conds[i2].values)) STATE.conds[i2].values = [];
        STATE.conds[i2].values.push({ value: v, label: v });
        renderConditions();
        return;
      }
      var cd = e.target.closest(".acc-chip-del");
      if (cd) {
        var n3 = cd.closest("[data-cond-index]");
        var i3 = parseInt(n3.dataset.condIndex, 10);
        STATE.conds[i3] = readCond(n3, i3);
        STATE.conds[i3].values.splice(parseInt(cd.dataset.chipIndex, 10), 1);
        renderConditions();
      }
    });
  }

  var addCond = $("accAddCondition");
  if (addCond) {
    addCond.addEventListener("click", function () {
      STATE.conds.push(newCond());
      renderConditions();
    });
  }
  var logicAny = $("accBuilderLogicAny");
  var logicAll = $("accBuilderLogicAll");
  function syncLogic() {
    if (logicAny && logicAll && logicAny.checked && logicAll.checked) logicAll.checked = false;
    if (logicAny && logicAll && !logicAny.checked && !logicAll.checked) logicAll.checked = true;
    renderConditions();
  }
  if (logicAny) logicAny.addEventListener("change", syncLogic);
  if (logicAll) logicAll.addEventListener("change", syncLogic);

  var tscope = $("accBuilderTargetScope");
  if (tscope) tscope.addEventListener("change", syncTargetRoleVisibility);

  var saveBtn = $("accBuilderSave");
  if (saveBtn) saveBtn.addEventListener("click", saveRule);
  var cancelBtn = $("accBuilderCancel");
  if (cancelBtn) {
    cancelBtn.addEventListener("click", function () {
      hideModal("accBuilderModal");
      show($("accDrawer"));
    });
  }
  var testRun = $("accTestRun");
  if (testRun) testRun.addEventListener("click", runTest);
  var testClose = $("accTestClose");
  if (testClose) testClose.addEventListener("click", function () { hideModal("accTestModal"); });

  var refresh = $("accRefresh");
  if (refresh) {
    refresh.addEventListener("click", function () {
      refresh.disabled = true;
      getJson(URLS.payload).then(function (r) {
        refresh.disabled = false;
        if (!r.success) { flash("danger", r.message || "Refresh failed."); return; }
        applyAbacPayload(r.abac);
        if (STATE.currentKey) { renderRuleList(STATE.currentKey); renderDrawerPreview(STATE.currentKey); }
        flash("success", "Conditions refreshed from the server.");
      });
    });
  }

  /* ---------------------------------------------------------------- boot -- */
  Array.prototype.slice.call(document.querySelectorAll("#rbacTbody tr[data-rbac-row]")).forEach(function (tr) {
    STATE.rowByKey.set(tr.dataset.key, tr);
  });

  wireFilters();
  paintRowBadges();

  document.addEventListener("rbac:matrix-updated", function (e) {
    if (e.detail && e.detail.rows) {
      e.detail.rows.forEach(function (r) {
        var tr = STATE.rowByKey.get(r.key);
        if (tr && r.abac) {
          tr.dataset.abacState = r.abac.state;
        }
      });
    }
    paintRowBadges();
  });
})();
