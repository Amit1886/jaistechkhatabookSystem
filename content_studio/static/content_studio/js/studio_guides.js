(() => {
  "use strict";

  function computeSmartSnap({ x, y, width, height, canvasWidth, canvasHeight, others, snapEnabled, zoom = 1, tolerance = 6 }) {
    if (!snapEnabled) {
      return { x: Math.round(x), y: Math.round(y), guides: [] };
    }
    const tol = Math.max(3, tolerance / Math.max(0.1, Number(zoom) || 1));
    const xTargets = [
      { pos: 0, kind: "canvas" },
      { pos: canvasWidth / 2, kind: "canvas" },
      { pos: canvasWidth, kind: "canvas" },
    ];
    const yTargets = [
      { pos: 0, kind: "canvas" },
      { pos: canvasHeight / 2, kind: "canvas" },
      { pos: canvasHeight, kind: "canvas" },
    ];
    for (const o of others || []) {
      const ox = Number(o.x) || 0, oy = Number(o.y) || 0;
      const ow = Number(o.width) || 0, oh = Number(o.height) || 0;
      xTargets.push({ pos: ox, kind: "element" }, { pos: ox + ow / 2, kind: "element" }, { pos: ox + ow, kind: "element" });
      yTargets.push({ pos: oy, kind: "element" }, { pos: oy + oh / 2, kind: "element" }, { pos: oy + oh, kind: "element" });
    }

    let bestX = null;
    const xEdges = [
      { offset: 0, val: x },
      { offset: width / 2, val: x + width / 2 },
      { offset: width, val: x + width },
    ];
    for (const edge of xEdges) {
      for (const t of xTargets) {
        const diff = Math.abs(edge.val - t.pos);
        if (diff <= tol && (!bestX || diff < bestX.diff)) {
          bestX = { diff, snapped: t.pos - edge.offset, guide: { axis: "x", pos: t.pos, kind: t.kind } };
        }
      }
    }

    let bestY = null;
    const yEdges = [
      { offset: 0, val: y },
      { offset: height / 2, val: y + height / 2 },
      { offset: height, val: y + height },
    ];
    for (const edge of yEdges) {
      for (const t of yTargets) {
        const diff = Math.abs(edge.val - t.pos);
        if (diff <= tol && (!bestY || diff < bestY.diff)) {
          bestY = { diff, snapped: t.pos - edge.offset, guide: { axis: "y", pos: t.pos, kind: t.kind } };
        }
      }
    }

    const guides = [];
    const finalX = bestX ? (guides.push(bestX.guide), Math.round(bestX.snapped)) : Math.round(x);
    const finalY = bestY ? (guides.push(bestY.guide), Math.round(bestY.snapped)) : Math.round(y);
    return { x: finalX, y: finalY, guides };
  }

  let rafId = 0;
  function ensureLayer(container) {
    if (!container) return null;
    let layer = container.querySelector(".smart-guides-layer");
    if (!layer) {
      layer = document.createElement("div");
      layer.className = "smart-guides-layer";
      layer.style.cssText = "position:absolute;inset:0;pointer-events:none;z-index:9999;overflow:visible;";
      container.appendChild(layer);
    }
    return layer;
  }

  function renderGuides(container, guides) {
    if (!container) return;
    if (rafId) cancelAnimationFrame(rafId);
    rafId = requestAnimationFrame(() => {
      const layer = ensureLayer(container);
      if (!layer) return;
      layer.replaceChildren();
      for (const g of guides || []) {
        const line = document.createElement("div");
        line.className = `smart-guide smart-guide-${g.axis} smart-guide-${g.kind}`;
        const color = g.kind === "canvas" ? "#3b82f6" : "#ec4899";
        if (g.axis === "x") {
          line.style.cssText = `position:absolute;top:0;bottom:0;left:${g.pos}px;width:1px;background:${color};pointer-events:none;`;
        } else {
          line.style.cssText = `position:absolute;left:0;right:0;top:${g.pos}px;height:1px;background:${color};pointer-events:none;`;
        }
        layer.appendChild(line);
      }
    });
  }

  function clearGuides(container) {
    if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }
    const layer = container?.querySelector(".smart-guides-layer");
    if (layer) layer.replaceChildren();
  }

  window.StudioGuides = {
    computeSmartSnap,
    renderGuides,
    clearGuides,
  };
})();
