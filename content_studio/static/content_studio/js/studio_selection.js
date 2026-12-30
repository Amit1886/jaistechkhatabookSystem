(() => {
  "use strict";

  function normalizeRect(x1, y1, x2, y2) {
    const left = Math.min(x1, x2);
    const top = Math.min(y1, y2);
    const right = Math.max(x1, x2);
    const bottom = Math.max(y1, y2);
    return { left, top, right, bottom, width: right - left, height: bottom - top };
  }

  function intersects(a, b) {
    return !(b.left > a.right || b.right < a.left || b.top > a.bottom || b.bottom < a.top);
  }

  function selectByMarquee({ rect, elements, existingSelected, additive = false }) {
    const next = additive ? new Set(Array.from(existingSelected || []).map(String)) : new Set();
    for (const el of elements || []) {
      if (el.style && el.style.hidden) continue;
      const elRect = {
        left: Number(el.x) || 0,
        top: Number(el.y) || 0,
        right: (Number(el.x) || 0) + (Number(el.width) || 0),
        bottom: (Number(el.y) || 0) + (Number(el.height) || 0),
      };
      if (intersects(rect, elRect)) {
        next.add(String(el.id));
      }
    }
    return next;
  }

  function computeBoundingBox(elements) {
    if (!Array.isArray(elements) || elements.length < 2) return null;
    let left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity;
    for (const el of elements) {
      const x = Number(el.x) || 0, y = Number(el.y) || 0;
      const w = Number(el.width) || 0, h = Number(el.height) || 0;
      if (x < left) left = x;
      if (y < top) top = y;
      if (x + w > right) right = x + w;
      if (y + h > bottom) bottom = y + h;
    }
    if (!isFinite(left)) return null;
    return { left, top, right, bottom, width: right - left, height: bottom - top };
  }

  function ensureLayer(container) {
    if (!container) return null;
    let layer = container.querySelector(".selection-overlay-layer");
    if (!layer) {
      layer = document.createElement("div");
      layer.className = "selection-overlay-layer";
      layer.style.cssText = "position:absolute;inset:0;pointer-events:none;z-index:9998;overflow:visible;";
      container.appendChild(layer);
    }
    return layer;
  }

  function renderSelectionOverlay(container, { marqueeRect = null, multiBox = null } = {}) {
    const layer = ensureLayer(container);
    if (!layer) return;
    layer.replaceChildren();
    if (multiBox) {
      const box = document.createElement("div");
      box.className = "multi-select-bbox";
      box.style.cssText = `position:absolute;left:${multiBox.left}px;top:${multiBox.top}px;width:${multiBox.width}px;height:${multiBox.height}px;border:1.5px dashed #2563eb;background:rgba(37,99,235,0.04);pointer-events:none;box-sizing:border-box;`;
      layer.appendChild(box);
    }
    if (marqueeRect) {
      const m = document.createElement("div");
      m.className = "marquee-selection-box";
      m.style.cssText = `position:absolute;left:${marqueeRect.left}px;top:${marqueeRect.top}px;width:${marqueeRect.width}px;height:${marqueeRect.height}px;border:1px solid #2563eb;background:rgba(37,99,235,0.12);pointer-events:none;box-sizing:border-box;`;
      layer.appendChild(m);
    }
  }

  function groupElements(elements, selectedIds, generateId = () => `grp_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`) {
    const ids = new Set(Array.from(selectedIds || []).map(String));
    const targets = (elements || []).filter((el) => ids.has(String(el.id)) && !(el.style && el.style.hidden));
    if (targets.length < 2) return null;
    const gid = generateId();
    for (const el of targets) {
      el.style = el.style && typeof el.style === "object" ? el.style : {};
      el.style.group_id = gid;
    }
    return gid;
  }

  function ungroupElements(elements, selectedIds) {
    const ids = new Set(Array.from(selectedIds || []).map(String));
    const groupIds = new Set();
    for (const el of elements || []) {
      if (ids.has(String(el.id)) && el.style && el.style.group_id) {
        groupIds.add(String(el.style.group_id));
      }
    }
    if (!groupIds.size) return false;
    for (const el of elements || []) {
      if (el.style && el.style.group_id && groupIds.has(String(el.style.group_id))) {
        delete el.style.group_id;
      }
    }
    return true;
  }

  function expandGroupSelection(elements, clickedEl, existingSelected, additive = false) {
    const next = additive ? new Set(Array.from(existingSelected || []).map(String)) : new Set();
    const gid = clickedEl?.style?.group_id;
    const members = gid
      ? (elements || []).filter((el) => !(el.style && el.style.hidden) && el.style && String(el.style.group_id) === String(gid))
      : [clickedEl];
    const allAlready = additive && members.every((m) => next.has(String(m.id)));
    for (const m of members) {
      if (allAlready) next.delete(String(m.id));
      else next.add(String(m.id));
    }
    return next;
  }

  function remapGroupIds(clonedElements, generateId = () => `grp_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`) {
    const map = new Map();
    for (const el of clonedElements || []) {
      if (el.style && el.style.group_id) {
        const oldId = String(el.style.group_id);
        if (!map.has(oldId)) map.set(oldId, generateId());
        el.style.group_id = map.get(oldId);
      }
    }
    return clonedElements;
  }

  window.StudioSelection = {
    normalizeRect,
    intersects,
    selectByMarquee,
    computeBoundingBox,
    renderSelectionOverlay,
    groupElements,
    ungroupElements,
    expandGroupSelection,
    remapGroupIds,
  };
})();
