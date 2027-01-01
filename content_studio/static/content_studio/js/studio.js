(() => {
  "use strict";
  const cfg = window.STUDIO_CONFIG || {};
  const $ = (id) => document.getElementById(id);
  const json = (id, fallback) => { try { return JSON.parse($(id)?.textContent || ""); } catch (_) { return fallback; } };
  const copy = (v) => JSON.parse(JSON.stringify(v));
  const escapeHtml = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c]));
  const uid = () => `e_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
  const stage = $("stage"), frame = $("canvasFrame"), viewport = $("canvasViewport"), canvas = $("elementStage"), left = $("leftPanelContent"), right = $("rightPanelContent"), fileInput = $("mediaUpload");
  const scene = json("scene-data", {}), fonts = json("fonts-data", []), icons = json("icons-data", []), templates = json("templates-data", []), products = json("products-data", []);
  let media = json("media-data", []), elements = (scene.elements || []).map(normalize), pages = scene.pages || [];
  let project = Object.assign({id:cfg.projectId,title:cfg.title || "Untitled design",width:cfg.width || 1080,height:cfg.height || 1080,background_color:cfg.background_color || "#FFFFFF",metadata:{}}, scene.project || {});
  let selected = new Set(), tab = "elements", zoom = .7, history = [], historyIndex = -1, clipboard = [], saveTimer, draftTimer, saving = false, dirty = false, changeVersion = 0;
  const styleOf = (el) => (el.style && typeof el.style === "object") ? el.style : (el.style = {});
  function normalize(el) { return Object.assign({id:uid(),element_type:"text",x:40,y:40,width:180,height:100,rotation:0,opacity:1,content:"",style:{},z_index:0}, el || {}, {style:(el && el.style && typeof el.style === "object") ? el.style : {}}); }
  function snapshot() { return {project:copy(project),elements:copy(elements),pages:copy(pages)}; }
  function pushHistory() { history = history.slice(0, historyIndex + 1); history.push(snapshot()); historyIndex = history.length - 1; if (history.length > 60) { history.shift(); historyIndex--; } changeVersion += 1; dirty = true; scheduleDraftSave(); scheduleSave(); updateButtons(); }
  function restore(state) { project = Object.assign(project, state.project); elements = state.elements.map(normalize); pages = state.pages || []; selected.clear(); render(); }
  function change(fn) { fn(); pushHistory(); render(); }
  function undo() { if (historyIndex <= 0) return; restore(copy(history[--historyIndex])); dirty = true; scheduleDraftSave(); scheduleSave(); updateButtons(); }
  function redo() { if (historyIndex >= history.length - 1) return; restore(copy(history[++historyIndex])); dirty = true; scheduleDraftSave(); scheduleSave(); updateButtons(); }
  function topZ() { return elements.reduce((n,e) => Math.max(n, Number(e.z_index) || 0), 0) + 1; }
  function activeElements() { return elements.filter((e) => selected.has(String(e.id))); }
  function primary() { return activeElements().at(-1) || null; }
  function status(type, text) { const node = $("saveStatus"); if (!node) return; node.className = `badge ${type === "error" ? "bg-danger" : type === "saving" ? "bg-info" : "bg-success"}`; node.textContent = text || ({saving:"Saving…",error:"Save failed",saved:"Saved",idle:"Unsaved"}[type] || "Saved"); }
  function scheduleDraftSave() {
    clearTimeout(draftTimer);
    if (!window.StudioDrafts || !cfg.userId || !cfg.projectId) return;
    draftTimer = setTimeout(() => {
      window.StudioDrafts.saveDraft(cfg.userId, cfg.projectId, cfg.serverUpdatedAt, {
        title: project.title,
        width: project.width,
        height: project.height,
        background_color: project.background_color,
        metadata: project.metadata,
        pages,
        elements: elements.map((e) => ({element_type:e.element_type,x:e.x,y:e.y,width:e.width,height:e.height,rotation:e.rotation,opacity:e.opacity,content:e.content,style:e.style,z_index:e.z_index}))
      });
    }, 300);
  }
  function scheduleSave() { clearTimeout(saveTimer); status("idle"); saveTimer = setTimeout(save, 1200); }
  async function save() {
    if (saving) return; saving = true; const requestVersion = changeVersion; status("saving");
    const payload = {title:project.title,width:project.width,height:project.height,background_color:project.background_color,metadata:Object.assign({},project.metadata || {},{editor_schema:"jaistech.studio.scene.v1"}),pages,elements:elements.map((e) => ({element_type:e.element_type,x:e.x,y:e.y,width:e.width,height:e.height,rotation:e.rotation,opacity:e.opacity,content:e.content,style:e.style,z_index:e.z_index}))};
    try { const response = await fetch(cfg.saveUrl, {method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRFToken":cfg.csrfToken || ""},body:JSON.stringify(payload)}); if (!response.ok) throw new Error(`HTTP ${response.status}`); const result = await response.json(); project.title = result.title || project.title; $("editorTitle").textContent = project.title; clearTimeout(draftTimer); window.StudioDrafts?.clearDraft(cfg.userId, cfg.projectId); $("draftRecoveryBanner")?.classList.add("d-none"); $("draftRecoveryBanner")?.classList.remove("d-flex"); if (changeVersion === requestVersion) { dirty = false; status("saved"); } else { status("idle"); } }
    catch (error) { console.error("Studio save failed", error); status("error"); }
    finally { saving = false; if (dirty) scheduleSave(); }
  }
  function sizeCanvas() { stage.style.width = `${project.width}px`; stage.style.height = `${project.height}px`; stage.style.background = project.background_color || "#FFFFFF"; frame.style.width = `${Math.round(project.width * zoom)}px`; frame.style.height = `${Math.round(project.height * zoom)}px`; stage.style.transform = `scale(${zoom})`; }
  function safeSvg(value) { const markup = String(value || ""); return /^\s*<svg[\s>]/i.test(markup) && !/<script|<foreignObject|javascript:|\son\w+\s*=/i.test(markup) ? markup : ""; }
  function renderVisual(box, el) {
    if (window.StudioScenePreview?.renderVisual) {
      window.StudioScenePreview.renderVisual(box, el, { qrUrl: cfg.qrUrl, icons, safeSvg, placeholderText: "Add text" });
      return;
    }
    const type = el.element_type, style = styleOf(el); box.replaceChildren(); box.style.opacity = String(el.opacity ?? 1); box.style.transform = `rotate(${Number(el.rotation) || 0}deg)`;
    if (type === "text") { const node = document.createElement("div"); node.className="text-el"; node.textContent=el.content || "Add text"; node.style.fontFamily=style.font_family || "Arial"; node.style.fontSize=`${style.font_size || 32}px`; node.style.fontWeight=style.font_weight || "400"; node.style.fontStyle=style.italic ? "italic" : "normal"; node.style.textDecoration=style.underline ? "underline" : "none"; node.style.color=style.color || "#111827"; node.style.textAlign=style.text_align || "left"; node.style.lineHeight=style.line_height || "1.2"; node.style.letterSpacing=`${style.letter_spacing || 0}px`; node.style.background=style.background_color || "transparent"; if(style.shadow?.color) node.style.textShadow=`${style.shadow.x || 2}px ${style.shadow.y || 2}px ${style.shadow.blur || 3}px ${style.shadow.color}`; box.append(node); return; }
    if (["image","sticker","svg"].includes(type)) { const node = document.createElement("img"); node.className="el-img"; node.src=el.content || style.url || ""; node.alt=type; node.draggable=false; node.style.objectFit=style.fit || "cover"; node.style.objectPosition=`${Math.round((style.crop?.x ?? .5)*100)}% ${Math.round((style.crop?.y ?? .5)*100)}%`; box.append(node); return; }
    if (type === "video") { const node = document.createElement("video"); node.className="el-img"; node.src=el.content || ""; node.muted=true; node.loop=true; node.playsInline=true; node.preload="metadata"; node.addEventListener("canplay",() => node.play().catch(() => {}),{once:true}); box.append(node); return; }
    if (type === "shape") { const node=document.createElement("div");node.className="shape-el";node.style.background=style.fill || "#2563eb";node.style.border=style.stroke ? `${style.stroke_width || 2}px solid ${style.stroke}` : "none";node.style.borderRadius=style.shape === "circle" ? "50%" : `${style.border_radius || 0}px`;box.append(node);return; }
    if (type === "line") { const node=document.createElement("div");node.className="line-el";node.style.height=`${style.stroke_width || 4}px`;node.style.background=style.color || "#111827";box.append(node);return; }
    if (type === "frame") { const node=document.createElement("div");node.className="frame-el";node.style.border=`${style.stroke_width || 4}px solid ${style.stroke || "#111827"}`;node.style.borderRadius=`${style.border_radius || 0}px`;box.append(node);return; }
    if (type === "qr") { const wrap=document.createElement("div");wrap.style.cssText="width:100%;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;";const node=document.createElement("img");node.className="el-img";node.style.maxHeight="calc(100% - 14px)";node.style.objectFit="contain";node.alt="QR code";node.src=`${cfg.qrUrl}?data=${encodeURIComponent(el.content || "https://jaistech.local")}&size=${Math.max(el.width, el.height)}`;const modeLabels={dynamic_upi:"Dynamic UPI",static_upi:"Static UPI",invoice_reference:"Invoice Reference"};const badge=document.createElement("div");badge.textContent=modeLabels[style.qr_mode]||"Dynamic UPI";badge.style.cssText="font-size:9px;line-height:1.1;color:#374151;background:#f3f4f6;border-radius:3px;padding:1px 4px;margin-top:2px;white-space:nowrap;";wrap.append(node,badge);box.append(wrap);return; }
    if (type === "icon") { const node=document.createElement("span");node.className="icon-el";const icon=icons.find((i) => i.name === el.content);const markup=safeSvg(icon?.svg_content || el.content);if(markup)node.innerHTML=markup;else node.textContent="★";box.append(node); }
  }
  function point(event) { const rect = frame.getBoundingClientRect(); return {x:(event.clientX - rect.left)/zoom,y:(event.clientY - rect.top)/zoom}; }
  function snap(value) { return project.metadata?.snap === false ? Math.round(value) : Math.round(value / 5) * 5; }
  function pointerDrag(event, move, finish) { event.preventDefault(); const onMove=(e)=>move(e), onUp=()=>{document.removeEventListener("pointermove",onMove);document.removeEventListener("pointerup",onUp);finish?.();};document.addEventListener("pointermove",onMove);document.addEventListener("pointerup",onUp); }
  function startMove(event, el) {
    if (event.button !== 0 || styleOf(el).locked) return;
    const items = selected.has(String(el.id)) ? activeElements().filter((item) => !styleOf(item).locked) : [el];
    const itemIds = new Set(items.map((item) => String(item.id)));
    const others = elements.filter((o) => !itemIds.has(String(o.id)) && !styleOf(o).hidden && !styleOf(o).locked);
    const origin = point(event), initial = items.map((item) => ({item, x: item.x, y: item.y}));
    const anchor = initial[0];
    let changed = false;
    pointerDrag(event, (e) => {
      const p = point(e), dx = p.x - origin.x, dy = p.y - origin.y;
      if (window.StudioGuides && anchor) {
        const res = window.StudioGuides.computeSmartSnap({
          x: anchor.x + dx, y: anchor.y + dy,
          width: anchor.item.width, height: anchor.item.height,
          canvasWidth: project.width, canvasHeight: project.height,
          others, snapEnabled: project.metadata?.snap !== false, zoom
        });
        const sdx = res.x - anchor.x, sdy = res.y - anchor.y;
        initial.forEach(({item, x, y}) => { item.x = x + sdx; item.y = y + sdy; });
        changed = true;
        renderCanvas();
        window.StudioGuides.renderGuides(canvas, res.guides);
      } else {
        initial.forEach(({item, x, y}) => { item.x = snap(x + dx); item.y = snap(y + dy); });
        changed = true;
        renderCanvas();
      }
    }, () => {
      window.StudioGuides?.clearGuides(canvas);
      if (changed) { pushHistory(); renderInspector(); }
    });
  }
  function startResize(event, el, corner) { if (styleOf(el).locked) return; const origin=point(event), start={x:el.x,y:el.y,w:el.width,h:el.height};let changed=false;pointerDrag(event,(e)=>{const p=point(e),dx=p.x-origin.x,dy=p.y-origin.y;let x=start.x,y=start.y,w=start.w,h=start.h;if(corner.includes("e"))w=Math.max(20,start.w+dx);if(corner.includes("s"))h=Math.max(20,start.h+dy);if(corner.includes("w")){w=Math.max(20,start.w-dx);x=start.x+(start.w-w);}if(corner.includes("n")){h=Math.max(20,start.h-dy);y=start.y+(start.h-h);}if(e.shiftKey){const ratio=start.w/start.h||1;if(corner.includes("e")||corner.includes("w"))h=Math.max(20,w/ratio);else w=Math.max(20,h*ratio);}el.x=snap(x);el.y=snap(y);el.width=snap(w);el.height=snap(h);changed=true;renderCanvas();},()=>{if(changed){pushHistory();renderInspector();}}); }
  function startRotate(event, el) { const center={x:el.x+el.width/2,y:el.y+el.height/2};let changed=false;pointerDrag(event,(e)=>{const p=point(e);el.rotation=Math.round(Math.atan2(p.y-center.y,p.x-center.x)*180/Math.PI+90);changed=true;renderCanvas();},()=>{if(changed){pushHistory();renderInspector();}}); }
  function renderCanvas() { sizeCanvas(); canvas.replaceChildren(); [...elements].sort((a,b)=>(a.z_index||0)-(b.z_index||0)).forEach((el)=>{if(styleOf(el).hidden)return;const wrap=document.createElement("div");wrap.className="element-wrapper";if(selected.has(String(el.id)))wrap.classList.add("selected");if(styleOf(el).locked)wrap.classList.add("locked");wrap.style.cssText=`left:${el.x}px;top:${el.y}px;width:${el.width}px;height:${el.height}px;z-index:${el.z_index || 0};`;const visual=document.createElement("div");visual.className="element-visual";renderVisual(visual,el);wrap.append(visual);wrap.addEventListener("pointerdown",(event)=>{if(event.target.closest(".resize-handle,.rotate-handle"))return;if(event.shiftKey||event.ctrlKey||event.metaKey){if(window.StudioSelection){selected=window.StudioSelection.expandGroupSelection(elements,el,selected,true);}else{selected.has(String(el.id))?selected.delete(String(el.id)):selected.add(String(el.id));}}else{if(window.StudioSelection){selected=window.StudioSelection.expandGroupSelection(elements,el,selected,false);}else{selected=new Set([String(el.id)]);}}render();startMove(event,el);});if(selected.has(String(el.id))&&!styleOf(el).locked){["nw","ne","sw","se"].forEach((corner)=>{const control=document.createElement("button");control.type="button";control.className=`resize-handle h-${corner}`;control.addEventListener("pointerdown",(e)=>startResize(e,el,corner));wrap.append(control);});const rotate=document.createElement("button");rotate.type="button";rotate.className="rotate-handle";rotate.textContent="↻";rotate.addEventListener("pointerdown",(e)=>startRotate(e,el));wrap.append(rotate);}canvas.append(wrap);}); if (window.StudioSelection) { const multiBox = window.StudioSelection.computeBoundingBox(activeElements()); window.StudioSelection.renderSelectionOverlay(canvas, { multiBox }); } }
  function add(type, extra={}) { const defaults={id:uid(),element_type:type,x:Math.max(30,project.width*.12),y:Math.max(30,project.height*.12),width:200,height:100,rotation:0,opacity:1,content:"",style:{},z_index:topZ()};if(type==="text")Object.assign(defaults,{content:"Add a heading",width:Math.min(560,project.width-80),style:{font_size:48,font_weight:"700",color:"#111827",text_align:"left"}});if(type==="shape")Object.assign(defaults,{width:180,height:120,style:{fill:"#2563eb",border_radius:12}});if(type==="line")Object.assign(defaults,{width:260,height:12,style:{color:"#111827",stroke_width:4}});if(type==="frame")Object.assign(defaults,{width:260,height:180,style:{stroke:"#111827",stroke_width:4,border_radius:12}});if(type==="qr")Object.assign(defaults,{width:160,height:160,content:"https://jaistech.local"});if(type==="icon")Object.assign(defaults,{width:80,height:80,content:icons[0]?.name || "star"});const el=normalize(Object.assign(defaults,extra));elements.push(el);selected=new Set([String(el.id)]);pushHistory();render(); }
  function deleteSelected(){if(!selected.size)return;change(()=>{elements=elements.filter((el)=>!selected.has(String(el.id)));selected.clear();});}
  function duplicateSelected(){const originals=activeElements();if(!originals.length)return;change(()=>{const clones=originals.map((el)=>normalize(Object.assign(copy(el),{id:uid(),x:Number(el.x)+20,y:Number(el.y)+20,z_index:topZ()})));window.StudioSelection?.remapGroupIds(clones);elements.push(...clones);selected=new Set(clones.map((el)=>String(el.id)));});}
  function groupSelected(){if(!window.StudioSelection)return;let gid=null;change(()=>{gid=window.StudioSelection.groupElements(elements,selected);});if(gid)toast("Elements grouped");}
  function ungroupSelected(){if(!window.StudioSelection)return;let ok=false;change(()=>{ok=window.StudioSelection.ungroupElements(elements,selected);});if(ok)toast("Group ungrouped");}
  function align(mode){const items=activeElements();if(!items.length)return;change(()=>items.forEach((el)=>{if(mode==="left")el.x=0;if(mode==="center")el.x=Math.round((project.width-el.width)/2);if(mode==="right")el.x=Math.round(project.width-el.width);if(mode==="top")el.y=0;if(mode==="middle")el.y=Math.round((project.height-el.height)/2);if(mode==="bottom")el.y=Math.round(project.height-el.height);}));}
  function toggle(key){if(!selected.size)return;change(()=>activeElements().forEach((el)=>styleOf(el)[key]=!styleOf(el)[key]));}
  function toast(message,isSuccess=true){const toastEl=$("studioLiveToast"),body=$("toastMessage");if(!toastEl||!body)return;body.innerHTML=`<i class="bi bi-${isSuccess?"check-circle-fill text-success":"exclamation-triangle-fill text-warning"}"></i> ${escapeHtml(message)}`;if(window.bootstrap?.Toast)new window.bootstrap.Toast(toastEl,{delay:3500}).show();}
  function action(name){if(name==="text")add("text");if(name==="heading")add("text",{content:"Add a heading",style:{font_size:56,font_weight:"700",color:"#111827"}});if(name==="price")add("text",{content:"₹0",style:{font_size:48,font_weight:"700",color:"#0f766e"}});if(name.startsWith("token:")){const t=name.slice(6);add("text",{content:t,style:{font_size:40,font_weight:"700",color:"#111827"}});toast(`Added ${t} token`);}if(name==="shape")add("shape");if(name==="circle")add("shape",{width:150,height:150,style:{fill:"#2563eb",shape:"circle"}});if(name==="line")add("line");if(name==="frame")add("frame");if(name==="qr")add("qr");if(name==="icon")add("icon");if(name==="upload")fileInput?.click();if(name==="front")change(()=>{const el=primary();if(el)el.z_index=topZ();});if(name==="back")change(()=>{const el=primary();if(el)el.z_index=Math.min(...elements.map((e)=>e.z_index||0))-1;});if(name==="lock")toggle("locked");if(name==="hide")toggle("hidden");if(name.startsWith("align-"))align(name.slice(6));}
  function tool(label,name,icon="bi-plus"){return `<button type="button" class="toolbox-item" data-action="${name}"><i class="bi ${icon}"></i>${label}</button>`;}
  function renderPanel(){if(!left)return;if(tab==="text"){const tokens=["{{product_name}}","{{sale_price}}","{{discount}}","{{business_name}}","{{phone}}","{{offer}}"].map((t)=>`<button type="button" class="btn btn-outline-secondary btn-sm py-0 px-2" data-action="token:${t}">${t}</button>`).join("");left.innerHTML=`<h6>Text</h6><div class="d-grid gap-2">${tool("Heading","heading","bi-type-h1")}${tool("Body text","text","bi-type")}${tool("Price","price","bi-currency-rupee")}</div><h6 class="mt-3">CRM Dynamic Tokens</h6><p class="small text-muted mb-2">Click to place dynamic data:</p><div class="d-flex flex-wrap gap-1 mb-2">${tokens}</div><p class="small text-muted mt-2">Hindi, English and Hinglish Unicode text is supported.</p>`;return;}if(tab==="media"){const cards=(list)=>list.map((item)=>`<button type="button" class="media-choice" data-media="${escapeHtml(JSON.stringify(item))}"><img src="${escapeHtml(item.url)}" alt=""><span>${escapeHtml(item.name)}</span></button>`).join("");left.innerHTML=`<h6>Media</h6><button class="btn btn-primary btn-sm w-100 mb-2" type="button" data-action="upload"><i class="bi bi-cloud-arrow-up me-1"></i>Upload image / video</button><p class="small text-muted">Images/SVG: 10 MB · MP4/WebM: 50 MB</p><h6>Your uploads</h6><div class="media-grid">${cards(media)||"<p class='small text-muted'>No uploads yet.</p>"}</div><h6>Product images</h6><div class="media-grid">${cards(products)||"<p class='small text-muted'>No product images.</p>"}</div>`;return;}if(tab==="templates"){left.innerHTML=`<h6>Apply template</h6><p class="small text-muted">This replaces the editable scene; undo is available.</p>${templates.map((t)=>`<button type="button" class="studio-template-choice" data-template="${t.id}"><span class="studio-template-choice-icon"><i class="bi bi-layout-text-window"></i></span><span><strong>${escapeHtml(t.title)}</strong><small>${escapeHtml(t.category || "Template")} · ${t.width || ""}×${t.height || ""}</small></span></button>`).join("")||"<p class='small text-muted'>No visible templates.</p>"}`;return;}if(tab==="background"){left.innerHTML=`<h6>Background</h6><label class="form-label small">Canvas color</label><input id="bgColor" type="color" class="form-control form-control-color w-100" value="${escapeHtml(project.background_color || "#FFFFFF")}"><label class="form-check mt-3"><input id="snapCheck" class="form-check-input" type="checkbox" ${project.metadata?.snap === false ? "" : "checked"}><span class="form-check-label">Snap to 5px grid</span></label>`;return;}if(tab==="layers"){left.innerHTML=`<h6>Layers</h6><div class="d-grid gap-2 mb-3">${tool("Bring to front","front","bi-layer-forward")}${tool("Send to back","back","bi-layer-backward")}${tool("Lock / unlock","lock","bi-lock")}${tool("Hide / show","hide","bi-eye-slash")}</div>${[...elements].sort((a,b)=>(b.z_index||0)-(a.z_index||0)).map((el)=>`<button class="layer-row ${selected.has(String(el.id))?"active":""}" data-layer="${el.id}"><i class="bi bi-${el.element_type === "text" ? "type" : el.element_type === "image" ? "image" : "square"}"></i><span>${escapeHtml(el.content || el.element_type)}</span><small>${styleOf(el).locked?"Locked":styleOf(el).hidden?"Hidden":""}</small></button>`).join("")||"<p class='small text-muted'>No elements.</p>"}`;return;}left.innerHTML=`<h6>Elements</h6><div class="d-grid gap-2">${tool("Text","text","bi-type")}${tool("Shape","shape","bi-square")}${tool("Circle","circle","bi-circle")}${tool("Line","line","bi-dash-lg")}${tool("Frame","frame","bi-bounding-box")}${tool("QR code","qr","bi-qr-code")}${tool("Icon","icon","bi-star")}</div><h6 class="mt-4">Align selected</h6><div class="btn-group w-100"><button class="btn btn-sm btn-outline-secondary" data-action="align-left">Left</button><button class="btn btn-sm btn-outline-secondary" data-action="align-center">Center</button><button class="btn btn-sm btn-outline-secondary" data-action="align-right">Right</button></div>`;}
  function number(label,key,value,min=-10000,max=10000){return `<label class="form-label small">${label}</label><input data-prop="${key}" type="number" min="${min}" max="${max}" class="form-control form-control-sm" value="${Number(value)||0}">`;}
  function renderInspector(){if(!right)return;const el=primary();if(!el){right.innerHTML=`<h6>Design</h6><label class="form-label small">Title</label><input id="designTitle" class="form-control form-control-sm" value="${escapeHtml(project.title)}"><div class="row g-2 mt-1"><div class="col-6">${number("Width","canvas-width",project.width,64,10000)}</div><div class="col-6">${number("Height","canvas-height",project.height,64,10000)}</div></div><button type="button" class="btn btn-sm btn-outline-primary w-100 mt-3" data-inspector="resize">Resize canvas</button>`;return;}const style=styleOf(el),type=el.element_type;right.innerHTML=`<h6>${escapeHtml(type)} inspector</h6><div class="row g-2"><div class="col-6">${number("X","x",el.x)}</div><div class="col-6">${number("Y","y",el.y)}</div><div class="col-6">${number("Width","width",el.width,20)}</div><div class="col-6">${number("Height","height",el.height,20)}</div><div class="col-6">${number("Rotation","rotation",el.rotation,-360,360)}</div><div class="col-6"><label class="form-label small">Opacity</label><input data-prop="opacity" type="range" min="0" max="1" step=".05" class="form-range" value="${el.opacity??1}"></div></div>${type==="text"?`<hr><label class="form-label small">Text</label><textarea data-content class="form-control form-control-sm" rows="3">${escapeHtml(el.content)}</textarea><div class="row g-2 mt-2"><div class="col-7"><label class="form-label small">Font</label><select data-style="font_family" class="form-select form-select-sm"><option value="">Default</option>${fonts.map((f)=>`<option value="${escapeHtml(f.family)}" ${style.font_family === f.family ? "selected" : ""}>${escapeHtml(f.name)}</option>`).join("")}</select></div><div class="col-5">${number("Size","style:font_size",style.font_size || 32,8,512)}</div></div><div class="btn-group w-100 mt-2"><button class="btn btn-sm btn-outline-secondary ${style.font_weight === "700" ? "active" : ""}" data-format="bold">B</button><button class="btn btn-sm btn-outline-secondary ${style.italic ? "active" : ""}" data-format="italic"><i>I</i></button><button class="btn btn-sm btn-outline-secondary ${style.underline ? "active" : ""}" data-format="underline"><u>U</u></button></div><div class="row g-2 mt-2"><div class="col-6"><label class="form-label small">Color</label><input data-style="color" type="color" class="form-control form-control-color w-100" value="${escapeHtml(style.color || "#111827")}"></div><div class="col-6"><label class="form-label small">Align</label><select data-style="text_align" class="form-select form-select-sm"><option value="left">Left</option><option value="center" ${style.text_align === "center" ? "selected" : ""}>Center</option><option value="right" ${style.text_align === "right" ? "selected" : ""}>Right</option></select></div></div>`:""}${["image","sticker","svg"].includes(type)?`<hr><h6>Crop focus</h6><div class="row g-2"><div class="col-6">${number("X","crop:x",style.crop?.x ?? .5,0,1)}</div><div class="col-6">${number("Y","crop:y",style.crop?.y ?? .5,0,1)}</div></div>`:""}${type==="shape"?`<hr><div class="row g-2"><div class="col-6"><label class="form-label small">Fill</label><input data-style="fill" type="color" class="form-control form-control-color w-100" value="${escapeHtml(style.fill || "#2563eb")}"></div><div class="col-6">${number("Radius","style:border_radius",style.border_radius || 0,0,500)}</div></div>`:""}<hr><div class="d-grid gap-2"><button class="btn btn-sm btn-outline-secondary" data-inspector="lock">${style.locked?"Unlock":"Lock"}</button><button class="btn btn-sm btn-outline-secondary" data-inspector="hide">${style.hidden?"Show":"Hide"}</button><button class="btn btn-sm btn-outline-danger" data-inspector="delete">Delete</button></div>`;}
  function render(){renderCanvas();renderPanel();renderInspector();updateButtons();}
  function setupMobilePanels(){const first=$('[data-panel-target="leftPanel"]'),leftPanel=$("leftPanel");if(first&&leftPanel){leftPanel.classList.add("mobile-open");}document.querySelectorAll("[data-panel-target]").forEach((button)=>button.addEventListener("click",()=>{const target=$(button.dataset.panelTarget),isOpen=target?.classList.toggle("mobile-open");document.querySelectorAll(".editor-panel").forEach((panel)=>{if(panel!==target)panel.classList.remove("mobile-open");});document.querySelectorAll("[data-panel-target]").forEach((item)=>item.classList.toggle("active",item===button&&isOpen!==false));}));}
  function updateButtons(){if($("undoBtn"))$("undoBtn").disabled=historyIndex<=0;if($("redoBtn"))$("redoBtn").disabled=historyIndex>=history.length-1;if($("deleteBtn"))$("deleteBtn").disabled=!selected.size;if($("duplicateBtn"))$("duplicateBtn").disabled=!selected.size;$("zoomValue").textContent=`${Math.round(zoom*100)}%`;}
  function zoomFit(){zoom=Math.max(.12,Math.min(1.5,(viewport.clientWidth-70)/project.width,(viewport.clientHeight-70)/project.height));render();}
  function useTemplate(id){const t=templates.find((item)=>String(item.id)===String(id));if(!t)return;const raw=t.config && typeof t.config === "object" ? t.config : {}, data=raw.scene && typeof raw.scene === "object" ? raw.scene : raw;change(()=>{elements=Array.isArray(data.elements)?data.elements.map(normalize):[];pages=Array.isArray(data.pages)?copy(data.pages):[];const d=data.project || data;if(d.width)project.width=Number(d.width);if(d.height)project.height=Number(d.height);if(d.background_color)project.background_color=d.background_color;selected.clear();});toast("Template applied");}
  async function upload(file){if(!file)return;const form=new FormData();form.append("file",file);status("saving","Uploading…");try{const response=await fetch(cfg.mediaUploadUrl,{method:"POST",credentials:"same-origin",headers:{"X-CSRFToken":cfg.csrfToken || ""},body:form}),data=await response.json();if(!response.ok)throw new Error(data.detail || "Upload failed");media.unshift(data.asset);tab="media";status("saved");toast("Media uploaded successfully");render();}catch(error){console.error(error);status("error",error.message);toast(error.message,false);}}
  function exportJson(){const blob=new Blob([JSON.stringify({schema:"jaistech.studio.scene.v1",project,elements,pages},null,2)],{type:"application/json"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=`${(project.title || "design").replace(/[^a-z0-9_-]+/gi,"-")}.json`;a.click();URL.revokeObjectURL(url);toast("Exported JSON");}
  async function fetchAiSuggestions(){const container=$("aiSuggestionsContainer");if(!container||!cfg.aiUrl)return;const goal=$("aiGoalSelect")?.value||"general",tone=$("aiToneSelect")?.value||"engaging",lang=$("aiLanguageSelect")?.value||"en";container.innerHTML=`<div class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm text-primary me-2"></div>Thinking marketing ideas...</div>`;try{const res=await fetch(`${cfg.aiUrl}?goal=${encodeURIComponent(goal)}&tone=${encodeURIComponent(tone)}&language=${encodeURIComponent(lang)}`,{credentials:"same-origin"});const data=await res.json();if(!res.ok)throw new Error(data.detail||"Could not fetch suggestions");const items=data.suggestions||[];if(!items.length){container.innerHTML=`<p class="text-muted small">No suggestions generated.</p>`;return;}container.innerHTML=items.map((it,idx)=>`<div class="card border-0 shadow-sm p-3 mb-2 bg-white"><div class="d-flex justify-content-between align-items-center mb-1"><span class="badge ${it.type==="headline"?"bg-primary":it.type==="hashtags"?"bg-secondary":it.type==="cta"?"bg-success":"bg-info text-white"} text-uppercase" style="font-size:10px;">${escapeHtml(it.type)}</span><div class="btn-group"><button type="button" class="btn btn-xs btn-outline-primary py-0 px-2" data-ai-insert="${idx}" title="Insert into canvas"><i class="bi bi-plus-lg me-1"></i>Insert</button><button type="button" class="btn btn-xs btn-outline-secondary py-0 px-2" data-ai-copy="${idx}" title="Copy"><i class="bi bi-clipboard"></i></button></div></div><p class="mb-0 text-dark small fw-medium" id="ai-text-${idx}">${escapeHtml(it.text)}</p></div>`).join("");container.querySelectorAll("[data-ai-insert]").forEach((btn)=>{btn.addEventListener("click",()=>{const text=items[Number(btn.dataset.aiInsert)]?.text||"";add("text",{content:text,width:Math.min(600,project.width-60),style:{font_size:38,font_weight:"700",color:"#0F172A"}});toast("Inserted into canvas!");const modalEl=$("aiAssistantModal");if(modalEl&&window.bootstrap?.Modal)window.bootstrap.Modal.getInstance(modalEl)?.hide();});});container.querySelectorAll("[data-ai-copy]").forEach((btn)=>{btn.addEventListener("click",()=>{const text=items[Number(btn.dataset.aiCopy)]?.text||"";navigator.clipboard?.writeText(text);toast("Copied to clipboard!");});});}catch(err){container.innerHTML=`<div class="alert alert-warning small mb-0">${escapeHtml(err.message)}</div>`;}}
  async function loadSocialAttempts(){const container=$("socialAttemptsList");if(!container||!cfg.socialUrl)return;try{const res=await fetch(cfg.socialUrl,{credentials:"same-origin",headers:{"X-Requested-With":"XMLHttpRequest"}});const data=await res.json();const attempts=data.attempts||[];if(!attempts.length){container.innerHTML=`<p class="text-muted small mb-0">No publish attempts yet.</p>`;return;}container.innerHTML=attempts.map((a)=>`<div class="border-bottom pb-2 mb-2"><div class="d-flex justify-content-between"><strong class="small text-uppercase">${escapeHtml(a.platform)}</strong><span class="badge ${a.status==="published"?"bg-success":a.status==="scheduled"?"bg-info":"bg-warning text-dark"}" style="font-size:10px;">${escapeHtml(a.status)}</span></div><div class="small text-truncate text-muted mt-1">${escapeHtml(a.caption||"No caption")}</div><small class="text-muted" style="font-size:10px;">${a.created_at?new Date(a.created_at).toLocaleString():""}</small></div>`).join("");}catch(_){container.innerHTML=`<span class="text-muted small">History unavailable</span>`;}}
  function bind(){document.querySelectorAll("[data-tab]").forEach((button)=>button.addEventListener("click",()=>{tab=button.dataset.tab;document.querySelectorAll("[data-tab]").forEach((x)=>x.classList.toggle("active",x===button));renderPanel();}));left.addEventListener("click",(event)=>{const b=event.target.closest("[data-action],[data-template],[data-media],[data-layer]");if(!b)return;if(b.dataset.action)action(b.dataset.action);if(b.dataset.template)useTemplate(b.dataset.template);if(b.dataset.layer){selected=new Set([String(b.dataset.layer)]);render();}if(b.dataset.media){try{const item=JSON.parse(b.dataset.media),video=/\.(mp4|webm)(\?|$)/i.test(item.url || "");add(video?"video":"image",{content:item.url,width:280,height:220,style:{fit:"cover"}});}catch(_){}}});left.addEventListener("change",(event)=>{if(event.target.id==="bgColor")change(()=>project.background_color=event.target.value);if(event.target.id==="snapCheck")change(()=>{project.metadata=project.metadata||{};project.metadata.snap=event.target.checked;});});right.addEventListener("change",(event)=>{const target=event.target,el=primary();if(target.id==="designTitle")change(()=>project.title=target.value.slice(0,200));if(!el)return;if(target.dataset.content!==undefined)change(()=>el.content=target.value);if(target.dataset.style)change(()=>styleOf(el)[target.dataset.style]=target.value);if(target.dataset.prop)change(()=>{const key=target.dataset.prop;if(key.startsWith("style:"))styleOf(el)[key.slice(6)]=Number(target.value);else if(key.startsWith("crop:")){styleOf(el).crop=styleOf(el).crop||{};styleOf(el).crop[key.slice(5)]=Number(target.value);}else el[key]=Number(target.value);});});right.addEventListener("click",(event)=>{const b=event.target.closest("[data-format],[data-inspector]");if(!b)return;const el=primary();if(b.dataset.format&&el)change(()=>{const s=styleOf(el),key=b.dataset.format;if(key==="bold")s.font_weight=s.font_weight==="700"?"400":"700";else s[key]=!s[key];});if(b.dataset.inspector==="resize"){const w=Number(right.querySelector("[data-prop='canvas-width']")?.value),h=Number(right.querySelector("[data-prop='canvas-height']")?.value);if(w>=64&&w<=10000&&h>=64&&h<=10000)change(()=>{project.width=w;project.height=h;});}if(b.dataset.inspector==="lock")toggle("locked");if(b.dataset.inspector==="hide")toggle("hidden");if(b.dataset.inspector==="delete")deleteSelected();});$("undoBtn").addEventListener("click",undo);$("redoBtn").addEventListener("click",redo);$("deleteBtn").addEventListener("click",deleteSelected);$("duplicateBtn").addEventListener("click",duplicateSelected);$("groupBtn")?.addEventListener("click",groupSelected);$("ungroupBtn")?.addEventListener("click",ungroupSelected);$("saveBtn").addEventListener("click",async()=>{await save();toast("Design saved successfully");});$("exportJsonBtn").addEventListener("click",exportJson);document.querySelectorAll("[data-export]").forEach((b)=>b.addEventListener("click",async()=>{await save();window.location.assign(cfg.exportBase.replace("FORMAT",b.dataset.export));}));$("zoomInBtn").addEventListener("click",()=>{zoom=Math.min(2,zoom+.1);render();});$("zoomOutBtn").addEventListener("click",()=>{zoom=Math.max(.1,zoom-.1);render();});$("zoomFitBtn").addEventListener("click",zoomFit);$("zoomResetBtn").addEventListener("click",()=>{zoom=1;render();});$("fullscreenBtn").addEventListener("click",()=>{const editor=$("studioEditor");document.fullscreenElement?document.exitFullscreen():editor.requestFullscreen?.();});fileInput?.addEventListener("change",()=>{upload(fileInput.files?.[0]);fileInput.value="";});$("aiSuggestBtn")?.addEventListener("click",()=>{const modalEl=$("aiAssistantModal");if(modalEl&&window.bootstrap?.Modal){new window.bootstrap.Modal(modalEl).show();fetchAiSuggestions();}});$("aiRegenerateBtn")?.addEventListener("click",fetchAiSuggestions);$("aiGoalSelect")?.addEventListener("change",fetchAiSuggestions);$("aiToneSelect")?.addEventListener("change",fetchAiSuggestions);$("aiLanguageSelect")?.addEventListener("change",fetchAiSuggestions);$("socialModalBtn")?.addEventListener("click",()=>{const modalEl=$("socialPublishModal");if(modalEl&&window.bootstrap?.Modal){new window.bootstrap.Modal(modalEl).show();loadSocialAttempts();}});$("submitSocialPublishBtn")?.addEventListener("click",async()=>{const button=$("submitSocialPublishBtn"),caption=$("socialCaptionInput")?.value||"",schedule=$("socialScheduleInput")?.value||"",platforms=[...document.querySelectorAll("#socialChannelPills input:checked")].map((i)=>i.value);if(!platforms.length){toast("Select at least one platform",false);return;}button.disabled=true;try{for(const platform of platforms){const form=new FormData();form.append("platform",platform);form.append("caption",caption);if(schedule)form.append("schedule_time",schedule);const res=await fetch(cfg.socialUrl,{method:"POST",credentials:"same-origin",headers:{"X-CSRFToken":cfg.csrfToken||"","X-Requested-With":"XMLHttpRequest"},body:form});if(!res.ok)throw new Error(`Publish failed (${platform})`);}toast("Social post recorded successfully!");loadSocialAttempts();}catch(e){toast(e.message,false);}finally{button.disabled=false;}});viewport.addEventListener("pointerdown",(event)=>{if(event.button!==0)return;if(!event.target.closest(".element-wrapper, .resize-handle, .rotate-handle, button, input, select, textarea")){const start=point(event),additive=event.shiftKey||event.ctrlKey||event.metaKey;let moved=false,lastRect=null;pointerDrag(event,(e)=>{const cur=point(e);if(!moved&&Math.hypot(cur.x-start.x,cur.y-start.y)<4)return;moved=true;lastRect=window.StudioSelection?.normalizeRect(start.x,start.y,cur.x,cur.y);if(window.StudioSelection&&lastRect){const multiBox=window.StudioSelection.computeBoundingBox(activeElements());window.StudioSelection.renderSelectionOverlay(canvas,{marqueeRect:lastRect,multiBox});}},()=>{if(moved&&lastRect&&window.StudioSelection){selected=window.StudioSelection.selectByMarquee({rect:lastRect,elements,existingSelected:selected,additive});render();}else if(!moved&&!additive){selected.clear();render();}});}});document.addEventListener("keydown",(event)=>{if(["INPUT","TEXTAREA","SELECT"].includes(document.activeElement?.tagName))return;const ctrl=event.ctrlKey||event.metaKey,key=event.key.toLowerCase();if(ctrl&&key==="s"){event.preventDefault();save();}if(ctrl&&key==="z"){event.preventDefault();event.shiftKey?redo():undo();}if(ctrl&&key==="y"){event.preventDefault();redo();}if(ctrl&&key==="c"){event.preventDefault();clipboard=copy(activeElements());}if(ctrl&&key==="v"){event.preventDefault();if(clipboard.length)change(()=>{const cloned=clipboard.map((el)=>normalize(Object.assign(el,{id:uid(),x:Number(el.x)+30,y:Number(el.y)+30,z_index:topZ()})));elements.push(...cloned);selected=new Set(cloned.map((el)=>String(el.id)));});}if(ctrl&&key==="g"){event.preventDefault();event.shiftKey?ungroupSelected():groupSelected();}if(ctrl&&key==="d"){event.preventDefault();duplicateSelected();}if(event.key==="Delete"||event.key==="Backspace"){event.preventDefault();deleteSelected();}if(["ArrowUp","ArrowDown","ArrowLeft","ArrowRight"].includes(event.key)&&selected.size){event.preventDefault();const dx=event.key==="ArrowLeft"?-1:event.key==="ArrowRight"?1:0,dy=event.key==="ArrowUp"?-1:event.key==="ArrowDown"?1:0;change(()=>activeElements().filter((el)=>!styleOf(el).locked).forEach((el)=>{el.x=snap(el.x+dx);el.y=snap(el.y+dy);}));}});window.addEventListener("beforeunload",(event)=>{if(dirty){event.preventDefault();event.returnValue="";}});}
  async function checkDraftRecovery() {
    if (!window.StudioDrafts || !cfg.userId || !cfg.projectId) return;
    const draft = await window.StudioDrafts.loadDraft(cfg.userId, cfg.projectId, cfg.serverUpdatedAt);
    const banner = $("draftRecoveryBanner");
    if (!draft || !banner) return;
    banner.classList.remove("d-none");
    banner.classList.add("d-flex");
    $("restoreDraftBtn")?.addEventListener("click", () => {
      const s = draft.scene;
      project.title = s.title || project.title;
      project.width = Number(s.width || project.width);
      project.height = Number(s.height || project.height);
      project.background_color = s.background_color || project.background_color;
      project.metadata = s.metadata || project.metadata;
      pages = Array.isArray(s.pages) ? copy(s.pages) : [];
      elements = Array.isArray(s.elements) ? s.elements.map(normalize) : [];
      selected.clear();
      pushHistory();
      render();
      banner.classList.add("d-none");
      banner.classList.remove("d-flex");
      status("idle", "Draft restored (unsaved)");
    }, {once: true});
    $("discardDraftBtn")?.addEventListener("click", async () => {
      await window.StudioDrafts.clearDraft(cfg.userId, cfg.projectId);
      banner.classList.add("d-none");
      banner.classList.remove("d-flex");
    }, {once: true});
  }
  window.StudioEasyBridge = {
    setBackgroundColor(color) {
      if (!color) return;
      change(() => { project.background_color = color; });
    },
    setFontFamily(font) {
      if (!font) return;
      change(() => elements.filter((el) => el.element_type === "text").forEach((el) => { styleOf(el).font_family = font; }));
    },
    setBaseFontSize(px) {
      const sz = Number(px);
      if (!sz || sz < 8 || sz > 72) return;
      change(() => elements.filter((el) => el.element_type === "text").forEach((el) => { styleOf(el).font_size = sz; }));
    },
    setPaperSize(size) {
      const dims = { a4: [794, 1123], a5: [559, 794], "80mm": [302, 720], "58mm": [219, 600] };
      const d = dims[size];
      if (!d) return;
      change(() => { project.width = d[0]; project.height = d[1]; });
    },
    setQrVisibility(visible) {
      change(() => elements.filter((el) => el.element_type === "qr").forEach((el) => { styleOf(el).hidden = !visible; }));
    },
    setQrMode(mode) {
      if (!["dynamic_upi", "static_upi", "invoice_reference"].includes(mode)) return;
      change(() => elements.filter((el) => el.element_type === "qr").forEach((el) => { styleOf(el).qr_mode = mode; }));
    },
    setRegionVisibility(region, visible) {
      const h = Number(project.height || 1123);
      const headerMax = Math.round(h * 0.16);
      const footerMin = Math.round(h * 0.80);
      change(() => elements.forEach((el) => {
        const y = Number(el.y || 0);
        const explicit = styleOf(el).region;
        const match = explicit ? explicit === region : ((region === "header" && y < headerMax) || (region === "footer" && y > footerMin));
        if (match) {
          styleOf(el).hidden = !visible;
        }
      }));
    },
    syncEasyControls() {
      const h = Number(project.height || 1123);
      const w = Number(project.width || 794);
      const headerMax = Math.round(h * 0.16);
      const footerMin = Math.round(h * 0.80);
      const headerEls = elements.filter((el) => styleOf(el).region ? styleOf(el).region === "header" : Number(el.y || 0) < headerMax);
      const footerEls = elements.filter((el) => styleOf(el).region ? styleOf(el).region === "footer" : Number(el.y || 0) > footerMin);
      const qrEls = elements.filter((el) => el.element_type === "qr");
      const hdrCb = $("easyShowHeader");
      const ftrCb = $("easyShowFooter");
      const qrCb = $("easyShowQr");
      if (hdrCb && headerEls.length) hdrCb.checked = !headerEls.some((el) => styleOf(el).hidden === true);
      if (ftrCb && footerEls.length) ftrCb.checked = !footerEls.some((el) => styleOf(el).hidden === true);
      if (qrCb && qrEls.length) qrCb.checked = !qrEls.some((el) => styleOf(el).hidden === true);
      const qrModeSel = $("easyQrMode");
      if (qrModeSel && qrEls.length) qrModeSel.value = styleOf(qrEls[0]).qr_mode || "dynamic_upi";
      const bgEl = $("easyBgColor");
      if (bgEl && project.background_color) bgEl.value = project.background_color;
      const firstText = elements.find((el) => el.element_type === "text" && styleOf(el).font_family);
      const fontSel = $("easyFontFamily");
      if (fontSel && firstText) fontSel.value = styleOf(firstText).font_family;
      const sizedText = elements.find((el) => el.element_type === "text" && styleOf(el).font_size);
      const fontSizeEl = $("easyFontSize");
      const fontSizeVal = $("easyFontSizeVal");
      if (fontSizeEl && sizedText) {
        const sz = Math.round(Number(styleOf(sizedText).font_size));
        fontSizeEl.value = String(sz);
        if (fontSizeVal) fontSizeVal.textContent = String(sz);
      }
      const paperSel = $("easyPaperSize");
      if (paperSel) {
        if (w <= 240) paperSel.value = "58mm";
        else if (w <= 340) paperSel.value = "80mm";
        else if (w <= 600) paperSel.value = "a5";
        else paperSel.value = "a4";
      }
    }
  };
  history=[snapshot()];historyIndex=0;bind();setupMobilePanels();render();window.StudioEasyBridge.syncEasyControls();setTimeout(zoomFit,0);checkDraftRecovery();
})();