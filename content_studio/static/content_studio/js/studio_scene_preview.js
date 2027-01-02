(() => {
  "use strict";

  function safeSvgDefault(value) {
    const markup = String(value || "");
    return /^\s*<svg[\s>]/i.test(markup) && !/<script|<foreignObject|javascript:|\son\w+\s*=/i.test(markup) ? markup : "";
  }

  function renderVisual(box, el, options = {}) {
    if (!box || !el || typeof el !== "object") return;
    const type = el.element_type;
    const style = (el.style && typeof el.style === "object") ? el.style : {};
    box.replaceChildren();
    box.style.opacity = String(el.opacity ?? 1);
    box.style.transform = `rotate(${Number(el.rotation) || 0}deg)`;

    if (type === "text") {
      const node = document.createElement("div");
      node.className = "text-el";
      node.textContent = el.content ?? options.placeholderText ?? "";
      node.style.fontFamily = style.font_family || "Arial";
      node.style.fontSize = `${Number(style.font_size || 12)}px`;
      node.style.fontWeight = style.font_weight || "400";
      node.style.fontStyle = style.italic ? "italic" : "normal";
      node.style.textDecoration = style.underline ? "underline" : "none";
      node.style.color = style.color || "#111827";
      node.style.textAlign = style.text_align || "left";
      node.style.lineHeight = style.line_height || "1.35";
      node.style.letterSpacing = `${Number(style.letter_spacing || 0)}px`;
      node.style.whiteSpace = "pre-wrap";
      node.style.background = style.background_color || "transparent";
      if (style.shadow?.color) {
        node.style.textShadow = `${style.shadow.x || 2}px ${style.shadow.y || 2}px ${style.shadow.blur || 3}px ${style.shadow.color}`;
      }
      box.appendChild(node);
      return;
    }

    if (["image", "sticker", "svg"].includes(type)) {
      const src = el.content || style.url || "";
      if (!src) {
        const ph = document.createElement("div");
        ph.className = "el-img-placeholder";
        ph.textContent = "Image";
        ph.style.cssText = "width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:#f1f5f9;color:#94a3b8;font-size:11px;border:1px dashed #cbd5e1;";
        box.appendChild(ph);
        return;
      }
      const node = document.createElement("img");
      node.className = "el-img";
      node.src = src;
      node.alt = type;
      node.draggable = false;
      node.style.cssText = `width:100%;height:100%;object-fit:${style.fit || "contain"};display:block;`;
      node.style.objectPosition = `${Math.round((style.crop?.x ?? 0.5) * 100)}% ${Math.round((style.crop?.y ?? 0.5) * 100)}%`;
      node.onerror = () => {
        const ph = document.createElement("div");
        ph.className = "el-img-placeholder";
        ph.textContent = "Image";
        ph.style.cssText = "width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:#f1f5f9;color:#94a3b8;font-size:11px;border:1px dashed #cbd5e1;";
        box.replaceChildren(ph);
      };
      box.appendChild(node);
      return;
    }

    if (type === "video") {
      const node = document.createElement("video");
      node.className = "el-img";
      node.src = el.content || "";
      node.muted = true;
      node.loop = true;
      node.playsInline = true;
      node.preload = "metadata";
      if (!options.readonly) {
        node.addEventListener("canplay", () => node.play().catch(() => {}), { once: true });
      }
      box.appendChild(node);
      return;
    }

    if (type === "shape") {
      const node = document.createElement("div");
      node.className = "shape-el";
      node.style.width = "100%";
      node.style.height = "100%";
      node.style.background = style.fill || style.background_color || "#e2e8f0";
      node.style.border = style.stroke ? `${style.stroke_width || 2}px solid ${style.stroke}` : "none";
      node.style.borderRadius = style.shape === "circle" ? "50%" : `${Number(style.border_radius || 0)}px`;
      box.appendChild(node);
      return;
    }

    if (type === "line") {
      const node = document.createElement("div");
      node.className = "line-el";
      node.style.width = "100%";
      node.style.height = `${Number(style.stroke_width || 4)}px`;
      node.style.background = style.color || "#111827";
      box.appendChild(node);
      return;
    }

    if (type === "frame") {
      const node = document.createElement("div");
      node.className = "frame-el";
      node.style.width = "100%";
      node.style.height = "100%";
      node.style.border = `${Number(style.stroke_width || 4)}px solid ${style.stroke || "#111827"}`;
      node.style.borderRadius = `${Number(style.border_radius || 0)}px`;
      box.appendChild(node);
      return;
    }

    if (type === "qr") {
      const node = document.createElement("img");
      node.className = "el-img";
      node.alt = "QR code";
      const qrBase = options.qrUrl || "/studio/qr/";
      node.src = `${qrBase}?data=${encodeURIComponent(el.content || "https://jaistech.local")}&size=${Math.max(Number(el.width) || 64, Number(el.height) || 64)}`;
      if (options.readonly) {
        box.appendChild(node);
        return;
      }
      const wrap = document.createElement("div");
      wrap.style.cssText = "width:100%;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;";
      node.style.maxHeight = "calc(100% - 14px)";
      node.style.objectFit = "contain";
      const modeLabels = {
        dynamic_upi: "Dynamic UPI",
        static_upi: "Static UPI",
        invoice_reference: "Invoice Reference",
      };
      const badge = document.createElement("div");
      badge.className = "qr-mode-badge";
      badge.textContent = modeLabels[style.qr_mode] || "Dynamic UPI";
      badge.style.cssText = "font-size:9px;line-height:1.1;color:#374151;background:#f3f4f6;border-radius:3px;padding:1px 4px;margin-top:2px;white-space:nowrap;";
      wrap.append(node, badge);
      box.appendChild(wrap);
      return;
    }

    if (type === "icon") {
      const node = document.createElement("span");
      node.className = "icon-el";
      const icons = Array.isArray(options.icons) ? options.icons : [];
      const icon = icons.find((i) => i.name === el.content);
      const safeSvg = options.safeSvg || safeSvgDefault;
      const markup = safeSvg(icon?.svg_content || el.content);
      if (markup) node.innerHTML = markup;
      else node.textContent = "★";
      box.appendChild(node);
    }
  }

  function render(container, config, zoom = 0.65) {
    if (!container || !config || typeof config !== "object") return false;
    const proj = config.project || {};
    const w = Number(proj.width || 794);
    const h = Number(proj.height || 1123);
    const bg = proj.background_color || "#FFFFFF";
    const els = Array.isArray(config.elements) ? [...config.elements] : [];
    els.sort((a, b) => (Number(a?.z_index) || 0) - (Number(b?.z_index) || 0));

    container.replaceChildren();
    const stage = document.createElement("div");
    stage.className = "studio-readonly-stage shadow-sm border mx-auto";
    stage.style.cssText = `position:relative;width:${w}px;height:${h}px;background:${bg};transform:scale(${zoom});transform-origin:top center;overflow:hidden;`;

    for (const el of els) {
      if (!el || typeof el !== "object") continue;
      const s = (el.style && typeof el.style === "object") ? el.style : {};
      if (s.hidden) continue;
      const node = document.createElement("div");
      node.className = "studio-readonly-element";
      node.style.cssText = `position:absolute;left:${Number(el.x) || 0}px;top:${Number(el.y) || 0}px;width:${Number(el.width) || 100}px;height:${Number(el.height) || 40}px;z-index:${Number(el.z_index) || 0};box-sizing:border-box;`;
      renderVisual(node, el, { readonly: true });
      stage.appendChild(node);
    }

    const wrap = document.createElement("div");
    wrap.style.cssText = `width:${Math.round(w * zoom)}px;height:${Math.round(h * zoom)}px;margin:0 auto;`;
    wrap.appendChild(stage);
    container.appendChild(wrap);
    return true;
  }

  window.StudioScenePreview = { render, renderVisual };
})();
