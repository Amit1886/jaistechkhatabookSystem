/**
 * Universal Frontend Permission Resolver (Phase 12)
 *
 * Centralized, reactive permission evaluation system matching backend authorization.
 * Evaluates:
 * - Module & Page-level visibility
 * - Granular action permissions: view, create, edit, delete, approve, export, print
 * - Prevents UI tampering: double-checks client actions against backend permissions
 * - Reacts to permission version updates & cache invalidations
 */
(function(window) {
  'use strict';

  var PermissionEngine = {
    _context: null,
    _listeners: [],

    init: function(context) {
      if (context) {
        this._context = context;
      } else if (window.__BILLENTRA_PERMISSION_CONTEXT__) {
        this._context = window.__BILLENTRA_PERMISSION_CONTEXT__;
      } else {
        this._context = {
          user_id: null,
          is_authenticated: false,
          is_staff: false,
          is_superuser: false,
          portal_type: "core_erp",
          page_key: "",
          module_key: "",
          allowed_actions: {},
          permissions: {},
          permission_version: 1
        };
      }
      this.enforceDOM();
      return this;
    },

    getContext: function() {
      return this._context || {};
    },

    setContext: function(newContext) {
      this._context = Object.assign({}, this._context, newContext);
      this.enforceDOM();
      this._notifyListeners();
    },

    /**
     * Checks if the user is authorized for a specific action on the current page or given module.
     * @param {string} action - 'view', 'create', 'edit', 'delete', 'approve', 'export', 'print'
     * @param {string} [moduleKey] - Optional target module (defaults to current page's module)
     * @returns {boolean}
     */
    can: function(action, moduleKey) {
      if (!this._context || !this._context.is_authenticated) {
        return false;
      }
      // Superusers and privileged staff have universal administrative access
      if (this._context.is_superuser || this._context.is_staff) {
        return true;
      }

      var act = String(action || "").toLowerCase();
      var mod = String(moduleKey || this._context.module_key || "").toLowerCase();

      // Check page-specific allowed actions first
      if (!moduleKey && this._context.allowed_actions && typeof this._context.allowed_actions[act] !== 'undefined') {
        return Boolean(this._context.allowed_actions[act]);
      }

      // Check module matrix permissions
      if (this._context.permissions && this._context.permissions[mod]) {
        var modPerms = this._context.permissions[mod];
        if (typeof modPerms[act] !== 'undefined') {
          return Boolean(modPerms[act]);
        }
      }

      // Check specific permission node: e.g. "billing_edit" or "perm:commerce.change_invoice"
      var nodeKey = mod ? (mod + '_' + act) : act;
      if (this._context.permissions && typeof this._context.permissions[nodeKey] !== 'undefined') {
        return Boolean(this._context.permissions[nodeKey]);
      }

      return false;
    },

    /**
     * Evaluates whether a target permission string is satisfied.
     */
    hasPerm: function(permNode) {
      if (!this._context || !this._context.is_authenticated) return false;
      if (this._context.is_superuser || this._context.is_staff) return true;
      if (!permNode) return true;

      var node = String(permNode).trim();
      if (this._context.permissions && typeof this._context.permissions[node] !== 'undefined') {
        return Boolean(this._context.permissions[node]);
      }
      return false;
    },

    /**
     * Traverses the DOM and enforces action-level permission rules on elements.
     * Supports:
     * - [data-perm-action="edit|delete|create|approve|export|print"]
     * - [data-perm-policy="hide|disable"] (default: hide)
     * - [data-perm-node="permission.node.key"]
     */
    enforceDOM: function(root) {
      var container = root || document;
      if (!container.querySelectorAll) return;

      var actionElements = container.querySelectorAll('[data-perm-action]');
      for (var i = 0; i < actionElements.length; i++) {
        var el = actionElements[i];
        var act = el.getAttribute('data-perm-action');
        var mod = el.getAttribute('data-perm-module') || this._context.module_key;
        var policy = (el.getAttribute('data-perm-policy') || 'hide').toLowerCase();

        var allowed = this.can(act, mod);
        if (!allowed) {
          if (policy === 'disable') {
            el.classList.add('is-perm-disabled');
            el.setAttribute('aria-disabled', 'true');
            el.setAttribute('tabindex', '-1');
            el.setAttribute('data-perm-denied-reason', 'Permission required: ' + act);
          } else {
            el.classList.add('is-perm-hidden');
            el.setAttribute('aria-hidden', 'true');
          }
        } else {
          el.classList.remove('is-perm-hidden', 'is-perm-disabled');
          el.removeAttribute('aria-disabled');
          el.removeAttribute('aria-hidden');
          el.removeAttribute('data-perm-denied-reason');
        }
      }

      var nodeElements = container.querySelectorAll('[data-perm-node]');
      for (var j = 0; j < nodeElements.length; j++) {
        var nodeEl = nodeElements[j];
        var nodeKey = nodeEl.getAttribute('data-perm-node');
        var nodePolicy = (nodeEl.getAttribute('data-perm-policy') || 'hide').toLowerCase();

        var nodeAllowed = this.hasPerm(nodeKey);
        if (!nodeAllowed) {
          if (nodePolicy === 'disable') {
            nodeEl.classList.add('is-perm-disabled');
            nodeEl.setAttribute('aria-disabled', 'true');
            nodeEl.setAttribute('tabindex', '-1');
          } else {
            nodeEl.classList.add('is-perm-hidden');
            nodeEl.setAttribute('aria-hidden', 'true');
          }
        } else {
          nodeEl.classList.remove('is-perm-hidden', 'is-perm-disabled');
          nodeEl.removeAttribute('aria-disabled');
          nodeEl.removeAttribute('aria-hidden');
        }
      }
    },

    subscribe: function(listener) {
      if (typeof listener === 'function') {
        this._listeners.push(listener);
      }
    },

    _notifyListeners: function() {
      for (var i = 0; i < this._listeners.length; i++) {
        try {
          this._listeners[i](this._context);
        } catch (e) {
          console.error('[Billentra PermEngine] Listener error:', e);
        }
      }
    },

    /**
     * Refreshes the client permission context dynamically from the backend contract endpoint.
     */
    refresh: function(callback) {
      var self = this;
      var pageKey = (self._context && self._context.page_key) ? self._context.page_key : "";
      var url = "/api/permissions/" + (pageKey ? ("?page_key=" + encodeURIComponent(pageKey)) : "");

      var xhr = new XMLHttpRequest();
      xhr.open("GET", url, true);
      xhr.setRequestHeader("Accept", "application/json");
      xhr.onreadystatechange = function() {
        if (xhr.readyState === 4) {
          if (xhr.status === 200) {
            try {
              var payload = JSON.parse(xhr.responseText);
              if (payload && payload.status === "success") {
                self.setContext({
                  user_id: payload.user.id,
                  is_authenticated: Boolean(payload.user.id),
                  is_staff: Boolean(payload.user.is_staff),
                  is_superuser: Boolean(payload.user.is_superuser),
                  portal_type: payload.portal_type,
                  page_key: payload.page_key,
                  module_key: payload.module_key,
                  allowed_actions: payload.page_actions || {},
                  permissions: payload.permissions || {},
                  permission_version: payload.permission_version
                });
                if (typeof callback === "function") callback(null, self._context);
              }
            } catch (err) {
              if (typeof callback === "function") callback(err);
            }
          } else {
            if (typeof callback === "function") callback(new Error("HTTP " + xhr.status));
          }
        }
      };
      xhr.send();
    }
  };

  // Expose globally
  window.BillentraPermissions = PermissionEngine;

  // Auto-init on DOMContentLoaded
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
      PermissionEngine.init();
    });
  } else {
    PermissionEngine.init();
  }
})(window);
