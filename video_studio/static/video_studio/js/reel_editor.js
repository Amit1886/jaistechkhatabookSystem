(() => {
  "use strict";

  const config = window.REEL_CONFIG || {};
  const sceneData = window.REEL_SCENE || {};
  const $ = (id) => document.getElementById(id);
  const escapeHtml = (v) =>
    String(v ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      "\"": "&quot;",
      "'": "&#39;"
    }[c]));

  // Default Standard Multi-Tracks
  const DEFAULT_TRACKS = [
    { id: "track_video_1", type: "video", name: "Video", icon: "bi-camera-video", color: "#2563eb", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_image_1", type: "image", name: "Images", icon: "bi-image", color: "#ea580c", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_graphic_1", type: "graphic", name: "Graphics", icon: "bi-palette", color: "#7c3aed", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_text_1", type: "text", name: "Text", icon: "bi-type", color: "#059669", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_overlay_1", type: "overlay", name: "Overlays", icon: "bi-layers", color: "#0d9488", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_caption_1", type: "caption", name: "Captions", icon: "bi-badge-cc", color: "#475569", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_voice_1", type: "voice", name: "Voice", icon: "bi-mic", color: "#0284c7", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_music_1", type: "music", name: "Music", icon: "bi-music-note-beamed", color: "#db2777", muted: false, locked: false, hidden: false, volume: 1.0 },
    { id: "track_sfx_1", type: "sfx", name: "SFX", icon: "bi-soundwave", color: "#f97316", muted: false, locked: false, hidden: false, volume: 1.0 },
  ];

  // Helper: map clip_type to default track id
  function defaultTrackForType(type) {
    if (type === "video") return "track_video_1";
    if (type === "image") return "track_image_1";
    if (type === "graphic") return "track_graphic_1";
    if (type === "caption") return "track_caption_1";
    if (type === "audio") return "track_music_1";
    if (type === "voice") return "track_voice_1";
    if (type === "sfx") return "track_sfx_1";
    if (type === "overlay") return "track_overlay_1";
    return "track_text_1";
  }

  // Metadata Initialization
  let metadata = sceneData.metadata || {};
  if (!Array.isArray(metadata.scenes) || metadata.scenes.length === 0) {
    metadata.scenes = [
      { id: "scene_1", name: "Scene 1", duration: Math.max(3.0, Number(config.duration || 6.0)), background: config.background_color || "#0F172A", transition: "fade" }
    ];
  }
  if (!Array.isArray(metadata.tracks) || metadata.tracks.length === 0) {
    metadata.tracks = JSON.parse(JSON.stringify(DEFAULT_TRACKS));
  }
  if (!Array.isArray(metadata.markers)) {
    metadata.markers = [];
  }

  // Core Project State
  let project = {
    id: config.projectId,
    title: config.title || "Untitled Reel",
    width: Number(config.width || 1080),
    height: Number(config.height || 1920),
    duration: Number(config.duration || 6.0),
    background_color: config.background_color || "#0F172A",
    metadata: metadata,
  };

  // Clips Initialization
  let clips = (sceneData.clips || []).map((c, i) => {
    const clipType = c.clip_type || "text";
    const trackId = c.style?.track || defaultTrackForType(clipType);
    return {
      id: c.id || `c_${Date.now()}_${i}`,
      clip_type: clipType,
      source_url: c.source_url || "",
      text: c.text || "",
      start_time: Number(c.start_time || 0),
      duration: Math.max(0.2, Number(c.duration || 3)),
      trim_start: Math.max(0, Number(c.trim_start || 0)),
      order: Number(c.order ?? i),
      transition: c.transition || "fade",
      style: Object.assign({
        track: trackId,
        z_index: Number(c.order ?? i),
        font_size: 48,
        color: "#FFFFFF",
        font_family: "Plus Jakarta Sans",
        text_align: "center",
        animation: "pop",
        animation_in: { type: "pop", duration: 0.5, direction: "from-bottom", delay: 0, easing: "ease-out" },
        animation_out: { type: "fade", duration: 0.4, direction: "to-top", delay: 0, easing: "ease-in" },
        emphasis: { type: "none", duration: 1.0, direction: "none", delay: 0, easing: "ease-in-out" },
        transition_data: { type: "fade", duration: 0.5, direction: "left", easing: "ease" },
        text_motion: "pop",
        position: "center",
        x: 0.5,
        y: 0.5,
        scale: 1.0,
        rotation: 0,
        opacity: 1.0,
        blur: 0,
        locked: false,
        hidden: false,
        bg_color: "transparent",
        volume: 1.0,
        fade_in: 0.0,
        fade_out: 0.0,
        muted: false,
        speed: 1.0,
        crop: { top: 0, bottom: 0, left: 0, right: 0 },
        filters: { brightness: 100, contrast: 100, saturate: 100, blur: 0, sepia: 0, grayscale: 0, hue_rotate: 0, invert: 0 },
        keyframes: { x: [], y: [], scale: [], rotation: [], opacity: [], blur: [], volume: [] }
      }, c.style || {})
    };
  });

  // Ensure starter clip if project is empty
  if (clips.length === 0) {
    clips.push({
      id: `c_${Date.now()}_0`,
      clip_type: "text",
      source_url: "",
      text: project.title || "Welcome to Studio",
      start_time: 0,
      duration: Math.max(0.2, Number(extraStyle.duration || 3.0)),
      trim_start: 0,
      order: 0,
      transition: "fade",
      style: {
        track: "track_text_1",
        z_index: 0,
        font_size: 52,
        color: "#FFFFFF",
        animation: "pop",
        animation_in: { type: "pop", duration: 0.5, direction: "from-bottom", delay: 0, easing: "ease-out" },
        animation_out: { type: "fade", duration: 0.4, direction: "to-top", delay: 0, easing: "ease-in" },
        emphasis: { type: "none", duration: 1.0, direction: "none", delay: 0, easing: "ease-in-out" },
        transition_data: { type: "fade", duration: 0.5, direction: "left", easing: "ease" },
        text_motion: "pop",
        position: "center",
        x: 0.5,
        y: 0.5,
        scale: 1.0,
        rotation: 0,
        opacity: 1.0,
        blur: 0,
        locked: false,
        hidden: false,
        bg_color: "transparent",
        volume: 1.0,
        fade_in: 0.0,
        fade_out: 0.0,
        muted: false,
        speed: 1.0,
        crop: { top: 0, bottom: 0, left: 0, right: 0 },
        filters: { brightness: 100, contrast: 100, saturate: 100, blur: 0, sepia: 0, grayscale: 0, hue_rotate: 0, invert: 0 },
        keyframes: { x: [], y: [], scale: [], rotation: [], opacity: [], blur: [], volume: [] }
      }
    });
  }

  // Playback & Interaction State
  let activeSceneIndex = 0;
  let currentTime = 0.0;
  let isPlaying = false;
  let isLooping = true;
  let selectedClipIndex = 0;
  let selectedClipIndices = new Set([0]);
  let zoomPixelsPerSecond = 80;
  let animationFrameId = null;
  let lastTimestamp = null;
  let isDraggingPlayhead = false;
  let saveTimer = null;
  let isSaving = false;
  let isDirty = false;
  let magneticSnapEnabled = true;

  // Viewport & Canvas Controls State
  let viewportZoom = "fit"; // 'fit', 0.5, 0.75, 1.0
  let showGrid = false;
  let showSafeArea = true;

  // Keyframe Editor State
  let showKeyframeBar = false;
  let selectedKeyframeProp = "x";
  let selectedKeyframeIndex = -1;

  // Internal Clipboard for Copy/Paste
  let internalClipboard = [];

  // Undo / Redo History Stack
  const undoStack = [];
  const redoStack = [];
  const MAX_HISTORY = 30;

  // Persistent project-asset caches. Object URLs are never persisted.
  const imageCache = new Map();
  const videoCache = new Map();
  const audioPreviewCache = new Map();
  let mediaAssets = [];

  function audioForClip(clip) {
    if (!clip?.source_url) return null;
    let audio = audioPreviewCache.get(clip.source_url);
    if (!audio) {
      audio = document.createElement("audio");
      audio.preload = "metadata";
      audio.src = clip.source_url;
      audio.addEventListener("error", () => {
        if (isPlaying) toast(`Audio cannot be played: ${clip.text || "selected audio"}`, false);
      });
      audioPreviewCache.set(clip.source_url, audio);
    }
    return audio;
  }

  function syncTimelineAudio(shouldPlay) {
    clips.filter((clip) => clip.clip_type === "audio" && clip.source_url).forEach((clip) => {
      const audio = audioForClip(clip);
      if (!audio) return;
      const track = (project.metadata.tracks || []).find((item) => item.id === clip.style?.track);
      const active = currentTime >= clip.start_time && currentTime < clip.start_time + clip.duration;
      const muted = Boolean(clip.style?.muted || track?.muted);
      audio.muted = muted;
      audio.volume = Math.max(0, Math.min(1, Number(clip.style?.volume ?? track?.volume ?? 1)));
      const desiredTime = Math.max(0, currentTime - clip.start_time + Number(clip.trim_start || 0));
      if (!active || !shouldPlay || muted) {
        if (!audio.paused) audio.pause();
        return;
      }
      if (Math.abs(audio.currentTime - desiredTime) > 0.25) {
        try { audio.currentTime = desiredTime; } catch (_) { /* Metadata may still be loading. */ }
      }
      if (audio.paused) audio.play().catch(() => {
        toast(`Browser blocked audio playback for ${clip.text || "audio"}. Click Play again.`, false);
      });
    });
  }

  function getImageAsset(url) {
    if (!url) return null;
    if (!imageCache.has(url)) {
      const image = new Image();
      image.decoding = "async";
      image.onload = () => renderCanvasFrame();
      image.onerror = () => {
        image.failed = true;
        renderCanvasFrame();
      };
      image.src = url;
      imageCache.set(url, image);
    }
    return imageCache.get(url);
  }

  function getVideoAsset(url) {
    if (!url) return null;
    if (!videoCache.has(url)) {
      const video = document.createElement("video");
      video.preload = "metadata";
      video.muted = true;
      video.playsInline = true;
      video.addEventListener("loadeddata", () => renderCanvasFrame(), { once: true });
      video.addEventListener("error", () => { video.failed = true; renderCanvasFrame(); }, { once: true });
      video.src = url;
      videoCache.set(url, video);
    }
    return videoCache.get(url);
  }

  function drawMediaCover(media, boxW, boxH) {
    const sourceW = media.videoWidth || media.naturalWidth || 0;
    const sourceH = media.videoHeight || media.naturalHeight || 0;
    if (!sourceW || !sourceH) return false;
    const scale = Math.max(boxW / sourceW, boxH / sourceH);
    const drawW = sourceW * scale;
    const drawH = sourceH * scale;
    ctx.save();
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(-boxW / 2, -boxH / 2, boxW, boxH, 12);
    else ctx.rect(-boxW / 2, -boxH / 2, boxW, boxH);
    ctx.clip();
    ctx.drawImage(media, -drawW / 2, -drawH / 2, drawW, drawH);
    ctx.restore();
    return true;
  }

  const canvas = $("reelCanvas");
  const ctx = canvas?.getContext("2d");
  const canvasContainer = $("canvasFrameContainer");

  // Format seconds to mm:ss.f or mm:ss:ff (30 fps)
  function formatTime(s, withFrames = false) {
    s = Math.max(0, s);
    const m = Math.floor(s / 60);
    const sec = Math.floor(s % 60);
    const frames = Math.floor((s % 1) * 30);
    if (withFrames) {
      return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}:${String(frames).padStart(2, "0")}`;
    }
    const secFrac = (s % 60).toFixed(1);
    return `${String(m).padStart(2, "0")}:${secFrac.padStart(4, "0")}`;
  }

  // Calculate project total duration
  function totalDuration() {
    let maxClip = clips.reduce((max, c) => Math.max(max, c.start_time + c.duration), 0);
    let scenesDur = (project.metadata.scenes || []).reduce((acc, sc) => acc + (Number(sc.duration) || 0), 0);
    return Math.max(1.0, maxClip, scenesDur, project.duration || 6.0);
  }

  // Toast Notification
  function toast(msg, isSuccess = true) {
    const toastEl = $("reelToast");
    const msgEl = $("reelToastMsg");
    if (!toastEl || !msgEl) return;
    msgEl.innerHTML = `<i class="bi bi-${isSuccess ? "check-circle-fill text-success" : "exclamation-triangle-fill text-warning"} me-2"></i> ${escapeHtml(msg)}`;
    if (window.bootstrap?.Toast) {
      new window.bootstrap.Toast(toastEl, { delay: 2800 }).show();
    }
  }

  // Save History Snapshot for Undo/Redo
  function pushState() {
    const snapshot = JSON.stringify({
      project: project,
      clips: clips,
    });
    undoStack.push(snapshot);
    if (undoStack.length > MAX_HISTORY) undoStack.shift();
    redoStack.length = 0;
    updateUndoRedoButtons();
    setDirty(true);
  }

  function undo() {
    if (undoStack.length === 0) return;
    const current = JSON.stringify({ project, clips });
    redoStack.push(current);
    const previous = JSON.parse(undoStack.pop());
    project = previous.project;
    clips = previous.clips;
    selectedClipIndex = Math.min(selectedClipIndex, Math.max(0, clips.length - 1));
    selectedClipIndices = new Set([selectedClipIndex]);
    updateUndoRedoButtons();
    refreshAll();
    scheduleSave();
    toast("Undo performed");
  }

  function redo() {
    if (redoStack.length === 0) return;
    const current = JSON.stringify({ project, clips });
    undoStack.push(current);
    const next = JSON.parse(redoStack.pop());
    project = next.project;
    clips = next.clips;
    selectedClipIndex = Math.min(selectedClipIndex, Math.max(0, clips.length - 1));
    selectedClipIndices = new Set([selectedClipIndex]);
    updateUndoRedoButtons();
    refreshAll();
    scheduleSave();
    toast("Redo performed");
  }

  function updateUndoRedoButtons() {
    const uBtn = $("undoBtn");
    const rBtn = $("redoBtn");
    if (uBtn) uBtn.disabled = undoStack.length === 0;
    if (rBtn) rBtn.disabled = redoStack.length === 0;
  }

  function setDirty(dirty = true) {
    isDirty = dirty;
    const pill = $("saveStatusPill");
    if (!pill) return;
    if (dirty && !isSaving) {
      pill.className = "save-pill status-dirty";
      pill.innerHTML = `<i class="bi bi-circle-fill" style="font-size:8px;"></i> <span class="save-text">Unsaved</span>`;
    }
  }

  // =========================================================
  // EASING & KEYFRAME ENGINE
  // =========================================================

  function evaluateEasing(type, t) {
    t = Math.max(0, Math.min(1, t));
    if (type === "linear") return t;
    if (type === "ease-in") return t * t * t;
    if (type === "ease-out") return 1 - Math.pow(1 - t, 3);
    if (type === "ease-in-out") return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    if (type.startsWith("cubic-bezier")) {
      // Elastic / spring approximation
      if (type.includes("Elastic") || type.includes("-0.55")) {
        const c4 = (2 * Math.PI) / 3;
        return t === 0 ? 0 : t === 1 ? 1 : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * c4) + 1;
      }
      if (type.includes("Spring") || type.includes("1.275")) {
        const s = 1.70158;
        return (t -= 1) * t * ((s + 1) * t + s) + 1;
      }
    }
    // Default standard ease
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  }

  // Interpolate property value for a clip at local time
  function getInterpolatedValue(clip, property, localTime) {
    const style = clip.style || {};
    const kfs = (style.keyframes && style.keyframes[property]) || [];
    const defaultValue = style[property] ?? (property === "scale" ? 1.0 : property === "opacity" ? 1.0 : property === "volume" ? 1.0 : property === "x" || property === "y" ? 0.5 : 0);

    if (!Array.isArray(kfs) || kfs.length === 0) {
      return defaultValue;
    }

    const sorted = [...kfs].sort((a, b) => a.time - b.time);
    if (localTime <= sorted[0].time) return sorted[0].val;
    if (localTime >= sorted[sorted.length - 1].time) return sorted[sorted.length - 1].val;

    for (let i = 0; i < sorted.length - 1; i++) {
      const k1 = sorted[i];
      const k2 = sorted[i + 1];
      if (localTime >= k1.time && localTime <= k2.time) {
        const span = k2.time - k1.time;
        if (span <= 0) return k1.val;
        const rawT = (localTime - k1.time) / span;
        const easedT = evaluateEasing(k2.easing || k1.easing || "ease", rawT);
        return k1.val + (k2.val - k1.val) * easedT;
      }
    }
    return defaultValue;
  }

  // =========================================================
  // VIEWPORT & CANVAS SIZING
  // =========================================================

  function setPreset(preset) {
    project.metadata = project.metadata || {};
    project.metadata.preset = preset;
    document.querySelectorAll(".aspect-ratio-selector button").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.preset === preset);
    });

    const label = $("projectPresetLabel");
    if (preset === "landscape") {
      project.width = 1920;
      project.height = 1080;
      if (label) label.textContent = "16:9 · 1920×1080 (Landscape)";
    } else if (preset === "square") {
      project.width = 1080;
      project.height = 1080;
      if (label) label.textContent = "1:1 · 1080×1080 (Square)";
    } else if (preset === "portrait") {
      project.width = 1080;
      project.height = 1350;
      if (label) label.textContent = "4:5 · 1080×1350 (Portrait)";
    } else {
      project.width = 1080;
      project.height = 1920;
      if (label) label.textContent = "9:16 · 1080×1920 (Reel)";
    }

    if (canvas) {
      canvas.width = project.width;
      canvas.height = project.height;
    }
    fitCanvasToStage();
    renderCanvasFrame();
    scheduleSave();
  }

  function fitCanvasToStage() {
    const wrapper = $("canvasStageWrapper");
    if (!wrapper || !canvas || !canvasContainer) return;

    const wrapperW = wrapper.clientWidth - 40;
    const wrapperH = wrapper.clientHeight - 40;
    if (wrapperW <= 0 || wrapperH <= 0) return;

    const aspect = project.width / project.height;
    let targetW, targetH;

    if (viewportZoom === "fit") {
      if (wrapperW / wrapperH > aspect) {
        targetH = wrapperH;
        targetW = targetH * aspect;
      } else {
        targetW = wrapperW;
        targetH = targetW / aspect;
      }
    } else {
      const zoomFactor = Number(viewportZoom) || 1.0;
      targetW = (project.width * zoomFactor) * (wrapperH / project.height);
      targetH = targetW / aspect;
    }

    canvasContainer.style.width = `${Math.round(targetW)}px`;
    canvasContainer.style.height = `${Math.round(targetH)}px`;

    const label = $("canvasZoomLabel");
    if (label) {
      label.textContent = viewportZoom === "fit" ? "Fit" : `${Math.round(Number(viewportZoom) * 100)}%`;
    }

    updateSelectionBox();
  }

  // =========================================================
  // WORKSPACE MODES & COLLAPSIBLE PANELS (Sections 3.B & 3.C)
  // =========================================================

  let currentStudioMode = "beginner"; // Default beginner-friendly Canva workflow
  let isLeftDrawerCollapsed = false;
  let isInspectorCollapsed = false;
  let isTimelineCollapsed = false;

  function setStudioMode(mode) {
    currentStudioMode = mode;
    const body = document.body;
    const beginnerBtn = $("beginnerModeBtn");
    const advancedBtn = $("advancedModeBtn");

    if (mode === "beginner") {
      body.classList.add("mode-beginner");
      body.classList.remove("mode-advanced");
      beginnerBtn?.classList.add("active");
      advancedBtn?.classList.remove("active");
      // Open templates tab by default in beginner mode
      switchTab("templates");
      toast("Switched to Beginner Mode: Canva-style creation with large, clear actions!");
    } else {
      body.classList.remove("mode-beginner");
      body.classList.add("mode-advanced");
      advancedBtn?.classList.add("active");
      beginnerBtn?.classList.remove("active");
      toast("Switched to Advanced Mode: Full multitrack timeline, keyframes & clip controls enabled.");
    }

    // Immediately recalculate canvas size for the freed or adjusted space
    setTimeout(() => {
      fitCanvasToStage();
      renderCanvasFrame();
    }, 280);
  }

  function toggleLeftDrawer() {
    isLeftDrawerCollapsed = !isLeftDrawerCollapsed;
    const drawer = $("leftDrawerPanel");
    const btn = $("toggleLeftDrawerBtn");
    if (drawer) {
      drawer.classList.toggle("collapsed", isLeftDrawerCollapsed);
    }
    if (btn) {
      btn.innerHTML = isLeftDrawerCollapsed ? `<i class="bi bi-chevron-bar-right"></i>` : `<i class="bi bi-chevron-bar-left"></i>`;
    }
    setTimeout(() => {
      fitCanvasToStage();
      renderCanvasFrame();
    }, 280);
  }

  function toggleInspector() {
    isInspectorCollapsed = !isInspectorCollapsed;
    const inspector = $("inspectorPanel");
    const btn = $("toggleInspectorBtn");
    if (inspector) {
      inspector.classList.toggle("collapsed", isInspectorCollapsed);
    }
    if (btn) {
      btn.innerHTML = isInspectorCollapsed ? `<i class="bi bi-chevron-bar-left"></i>` : `<i class="bi bi-chevron-bar-right"></i>`;
    }
    setTimeout(() => {
      fitCanvasToStage();
      renderCanvasFrame();
    }, 280);
  }

  function toggleTimelineShell() {
    isTimelineCollapsed = !isTimelineCollapsed;
    const shell = $("reelTimelineShell");
    const icon = $("timelineCollapseIcon");
    if (shell) {
      shell.classList.toggle("collapsed", isTimelineCollapsed);
    }
    if (icon) {
      icon.className = isTimelineCollapsed ? "bi bi-chevron-up" : "bi bi-chevron-down";
    }
    setTimeout(() => {
      fitCanvasToStage();
      renderCanvasFrame();
    }, 280);
  }

  // =========================================================
  // CANVAS RENDERING ENGINE (Keyframes, Animations, Transitions)
  // =========================================================

  function renderCanvasFrame() {
    if (!ctx || !canvas) return;
    const w = canvas.width;
    const h = canvas.height;

    // Reset filter
    ctx.filter = "none";

    // Project Background
    ctx.fillStyle = project.background_color || "#0F172A";
    ctx.fillRect(0, 0, w, h);

    // Subtle ambient sheen
    const grad = ctx.createLinearGradient(0, 0, 0, h);
    grad.addColorStop(0, "rgba(255, 255, 255, 0.02)");
    grad.addColorStop(1, "rgba(0, 0, 0, 0.45)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, w, h);

    // Active Clips sorted by z_index / order
    const trackMap = new Map((project.metadata.tracks || []).map((t) => [t.id, t]));
    const activeClips = clips.filter((c) => {
      const t = trackMap.get(c.style?.track);
      if (t && t.hidden) return false;
      if (c.style?.hidden) return false;
      return currentTime >= c.start_time && currentTime < c.start_time + c.duration;
    });

    activeClips.sort((a, b) => (a.style?.z_index ?? a.order ?? 0) - (b.style?.z_index ?? b.order ?? 0));

    activeClips.forEach((clip) => {
      const localTime = currentTime - clip.start_time;
      const progress = Math.max(0, Math.min(1, localTime / clip.duration));
      const style = clip.style || {};

      // 1. Evaluate Interpolated Properties from Keyframes
      let posX = w * getInterpolatedValue(clip, "x", localTime);
      let posY = h * getInterpolatedValue(clip, "y", localTime);
      let scale = getInterpolatedValue(clip, "scale", localTime);
      let rotation = getInterpolatedValue(clip, "rotation", localTime);
      let opacity = getInterpolatedValue(clip, "opacity", localTime);
      let blur = getInterpolatedValue(clip, "blur", localTime);

      // 2. Entrance & Exit Animations
      const animIn = style.animation_in || { type: style.animation || "fade", duration: 0.5, direction: "from-bottom", delay: 0 };
      const animOut = style.animation_out || { type: "fade", duration: 0.4, direction: "to-top", delay: 0 };
      const emphasis = style.emphasis || { type: "none" };

      // Entrance calculation
      if (localTime < animIn.duration) {
        const inP = Math.max(0, Math.min(1, localTime / animIn.duration));
        const inEase = evaluateEasing(animIn.easing || "ease-out", inP);
        const inType = animIn.type || "fade";

        if (inType === "fade") opacity *= inEase;
        else if (inType === "zoom") scale *= (0.2 + 0.8 * inEase);
        else if (inType === "pop") scale *= (inP < 0.6 ? 0.4 + inP : 1.15 - (inP - 0.6) * 0.375);
        else if (inType === "bounce") scale *= (1 + 0.3 * Math.sin(inP * Math.PI * 3) * (1 - inP));
        else if (inType === "rotate") rotation += (1 - inEase) * -180;
        else if (inType === "blur") blur += (1 - inEase) * 20;
        else if (inType === "slide") {
          const dist = 120 * (1 - inEase);
          if (animIn.direction === "from-left") posX -= dist;
          else if (animIn.direction === "from-right") posX += dist;
          else if (animIn.direction === "from-top") posY -= dist;
          else posY += dist;
        }
      }

      // Exit calculation
      const exitTimeRemaining = clip.duration - localTime;
      if (exitTimeRemaining < animOut.duration) {
        const outP = Math.max(0, Math.min(1, exitTimeRemaining / animOut.duration));
        const outEase = evaluateEasing(animOut.easing || "ease-in", outP);
        const outType = animOut.type || "fade";

        if (outType === "fade") opacity *= outEase;
        else if (outType === "zoom") scale *= outEase;
        else if (outType === "rotate") rotation += (1 - outEase) * 180;
        else if (outType === "blur") blur += (1 - outEase) * 20;
        else if (outType === "slide") {
          const dist = 120 * (1 - outEase);
          if (animOut.direction === "to-left") posX -= dist;
          else if (animOut.direction === "to-right") posX += dist;
          else if (animOut.direction === "to-bottom") posY += dist;
          else posY -= dist;
        }
      }

      // Emphasis calculation (looping throughout)
      if (emphasis.type === "pulse") {
        scale *= (1 + 0.05 * Math.sin(localTime * Math.PI * 2));
      } else if (emphasis.type === "shake") {
        posX += Math.sin(localTime * Math.PI * 16) * 4;
      } else if (emphasis.type === "float") {
        posY += Math.sin(localTime * Math.PI * 2) * 8;
      } else if (emphasis.type === "bounce") {
        posY += Math.abs(Math.sin(localTime * Math.PI * 3)) * -12;
      }

      // Transitions (Fade, Dissolve, Slide, Push, Wipe, Zoom, Blur, Flash, Spin, Glitch)
      const trans = style.transition_data || { type: clip.transition || "fade", duration: 0.5 };
      if (localTime < trans.duration && trans.type) {
        const tP = localTime / trans.duration;
        if (trans.type === "fade" || trans.type === "dissolve") {
          opacity *= tP;
        } else if (trans.type === "slide" || trans.type === "push") {
          posX += (1 - tP) * (trans.direction === "right" ? -w * 0.4 : w * 0.4);
        } else if (trans.type === "zoom") {
          scale *= (0.3 + 0.7 * tP);
        } else if (trans.type === "blur") {
          blur += (1 - tP) * 16;
        } else if (trans.type === "spin") {
          rotation += (1 - tP) * 360;
        } else if (trans.type === "flash") {
          // White flash burst
          opacity *= Math.min(1, tP * 2);
        } else if (trans.type === "glitch") {
          posX += (Math.random() - 0.5) * (1 - tP) * 30;
          posY += (Math.random() - 0.5) * (1 - tP) * 15;
        }
      }

      ctx.save();
      ctx.globalAlpha = Math.max(0, Math.min(1, opacity));

      // Build CSS Filter string
      const fl = style.filters || {};
      const filterParts = [];
      if (fl.brightness && fl.brightness !== 100) filterParts.push(`brightness(${fl.brightness}%)`);
      if (fl.contrast && fl.contrast !== 100) filterParts.push(`contrast(${fl.contrast}%)`);
      if (fl.saturate && fl.saturate !== 100) filterParts.push(`saturate(${fl.saturate}%)`);
      if (fl.sepia) filterParts.push(`sepia(${fl.sepia}%)`);
      if (fl.grayscale) filterParts.push(`grayscale(${fl.grayscale}%)`);
      if (fl.hue_rotate) filterParts.push(`hue-rotate(${fl.hue_rotate}deg)`);
      if (fl.invert) filterParts.push(`invert(${fl.invert}%)`);
      if (blur > 0) filterParts.push(`blur(${Math.round(blur)}px)`);
      if (filterParts.length) ctx.filter = filterParts.join(" ");

      // Clip Transform Matrix
      ctx.translate(posX, posY);
      if (rotation !== 0) ctx.rotate((rotation * Math.PI) / 180);
      ctx.scale(scale, scale);

      // Rendering by Clip Type
      if (clip.clip_type === "image" || (clip.clip_type === "video" && clip.source_url)) {
        const boxW = w * 0.85;
        const boxH = h * 0.55;

        // Background backing
        ctx.fillStyle = clip.clip_type === "video" ? "#0f172a" : "#1e293b";
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(-boxW / 2, -boxH / 2, boxW, boxH, 12);
        else ctx.rect(-boxW / 2, -boxH / 2, boxW, boxH);
        ctx.fill();

        // Label
        ctx.fillStyle = clip.clip_type === "video" ? "#38bdf8" : "#fb923c";
        ctx.font = `600 ${Math.round(w * 0.032)}px sans-serif`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(clip.text || (clip.clip_type === "video" ? "▶ Video Stream" : "Image Media"), 0, 0);

        // Persisted server media is drawn into the stage rather than shown as
        // a filename-only placeholder.  The fallback label above remains
        // visible while the browser is still loading the file.
        const media = clip.clip_type === "image" ? getImageAsset(clip.source_url) : getVideoAsset(clip.source_url);
        if (media && !media.failed) drawMediaCover(media, boxW, boxH);

      } else if (clip.clip_type === "graphic") {
        // Shapes & Badges
        const shape = style.shape || "box";
        ctx.fillStyle = style.color || "#7c3aed";
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = 4;
        ctx.beginPath();
        if (shape === "circle") {
          ctx.arc(0, 0, w * 0.15, 0, Math.PI * 2);
        } else if (shape === "star") {
          // 5-point star
          const r1 = w * 0.15;
          const r2 = r1 / 2;
          for (let st = 0; st < 10; st++) {
            const rad = (st * Math.PI) / 5;
            const dist = st % 2 === 0 ? r1 : r2;
            const sx = Math.sin(rad) * dist;
            const sy = -Math.cos(rad) * dist;
            if (st === 0) ctx.moveTo(sx, sy);
            else ctx.lineTo(sx, sy);
          }
          ctx.closePath();
        } else {
          // Box
          if (ctx.roundRect) ctx.roundRect(-w * 0.2, -h * 0.08, w * 0.4, h * 0.16, 10);
          else ctx.rect(-w * 0.2, -h * 0.08, w * 0.4, h * 0.16);
        }
        ctx.fill();
        ctx.stroke();

        if (clip.text) {
          ctx.fillStyle = "#ffffff";
          ctx.font = `700 ${Math.round(w * 0.035)}px sans-serif`;
          ctx.textAlign = "center";
          ctx.textBaseline = "middle";
          ctx.fillText(clip.text, 0, 0);
        }

      } else if (clip.clip_type === "text" || clip.clip_type === "caption" || clip.clip_type === "overlay") {
        // Text Motion Presets: character reveal, word reveal, typewriter, slide, fade, scale, bounce
        const fullText = clip.text || "";
        const baseFontSize = Number(style.font_size || 48) * (w / 1080);
        const fontFamily = style.font_family || "Plus Jakarta Sans, sans-serif";
        const textMotion = style.text_motion || style.animation || "pop";

        let displayText = fullText;
        if (textMotion === "typewriter") {
          const charCount = Math.floor(progress * fullText.length * 1.8);
          displayText = fullText.slice(0, Math.min(fullText.length, charCount)) + (progress < 0.9 ? "|" : "");
        } else if (textMotion === "character") {
          const charCount = Math.floor(progress * fullText.length * 1.5);
          displayText = fullText.slice(0, Math.min(fullText.length, charCount));
        } else if (textMotion === "word") {
          const words = fullText.split(" ");
          const wordCount = Math.floor(progress * words.length * 1.6);
          displayText = words.slice(0, Math.min(words.length, wordCount)).join(" ");
        }

        ctx.font = `700 ${Math.round(baseFontSize)}px ${fontFamily}`;
        ctx.textAlign = style.text_align || "center";
        ctx.textBaseline = "middle";

        const metrics = ctx.measureText(displayText || " ");
        const padX = baseFontSize * 0.55;
        const padY = baseFontSize * 0.35;
        const boxW = metrics.width + padX * 2;
        const boxH = baseFontSize + padY * 2;

        // Backdrop pill
        if (style.bg_color && style.bg_color !== "transparent") {
          ctx.fillStyle = style.bg_color;
        } else {
          ctx.fillStyle = "rgba(10, 15, 28, 0.72)";
        }

        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(-boxW / 2, -boxH / 2, boxW, boxH, 14);
        else ctx.rect(-boxW / 2, -boxH / 2, boxW, boxH);
        ctx.fill();

        // Text fill & shadow
        ctx.shadowColor = "rgba(0, 0, 0, 0.7)";
        ctx.shadowBlur = 12;
        ctx.fillStyle = style.color || "#FFFFFF";
        ctx.fillText(displayText, 0, 0);
      }

      ctx.restore();
    });

    // Timecode display update
    const curTimeEl = $("currentTimecode");
    if (curTimeEl) {
      curTimeEl.textContent = `${formatTime(currentTime, true)} / ${formatTime(totalDuration(), true)}`;
    }

    updateSelectionBox();
  }

  // Update Interactive Selection Box on Canvas
  function updateSelectionBox() {
    const box = $("layerSelectionBox");
    if (!box || !canvasContainer) return;

    const clip = clips[selectedClipIndex];
    if (!clip || clip.style?.hidden) {
      box.style.display = "none";
      return;
    }

    const cW = canvasContainer.clientWidth;
    const cH = canvasContainer.clientHeight;
    const style = clip.style || {};

    const localTime = Math.max(0, currentTime - clip.start_time);
    const normX = getInterpolatedValue(clip, "x", localTime);
    const normY = getInterpolatedValue(clip, "y", localTime);
    const centerX = normX * cW;
    const centerY = normY * cH;

    const baseFontSize = (style.font_size || 48) * (cW / project.width);
    const estW = Math.max(60, (clip.text?.length || 8) * baseFontSize * 0.58 + 24);
    const estH = Math.max(34, baseFontSize * 1.5);

    box.style.display = "block";
    box.style.width = `${estW}px`;
    box.style.height = `${estH}px`;
    box.style.left = `${centerX - estW / 2}px`;
    box.style.top = `${centerY - estH / 2}px`;
  }

  // =========================================================
  // MULTI-TRACK TIMELINE RENDERING
  // =========================================================

  function renderTimeline() {
    const trackHeaders = $("timelineTrackHeaders");
    const rowsContainer = $("timelineTrackRowsContainer");
    const ruler = $("timelineRuler");
    const markersTrack = $("timelineMarkersTrack");
    const snapLine = $("timelineSnapLine");

    if (!trackHeaders || !rowsContainer || !ruler) return;

    const totalDur = totalDuration();
    const timelineWidth = Math.max(1200, totalDur * zoomPixelsPerSecond + 200);

    const scrollArea = $("timelineScrollArea");
    if (scrollArea) {
      $("timelineTracks").style.width = `${timelineWidth}px`;
      $("timelineRuler").style.width = `${timelineWidth}px`;
      if (markersTrack) markersTrack.style.width = `${timelineWidth}px`;
    }

    // 1. Render Time Ruler & Frame Subticks
    ruler.replaceChildren();
    const stepSeconds = zoomPixelsPerSecond < 50 ? 2 : zoomPixelsPerSecond > 140 ? 0.5 : 1;
    for (let s = 0; s <= Math.ceil(totalDur) + 2; s += stepSeconds) {
      const tick = document.createElement("div");
      tick.className = "ruler-tick";
      tick.style.left = `${s * zoomPixelsPerSecond}px`;
      tick.textContent = formatTime(s);
      ruler.append(tick);

      // Minor subticks (frame stepping)
      for (let f = 1; f < 4; f++) {
        const sub = document.createElement("div");
        sub.className = "ruler-subtick";
        sub.style.left = `${(s + (f * stepSeconds) / 4) * zoomPixelsPerSecond}px`;
        ruler.append(sub);
      }
    }

    // 2. Render Markers on Marker Track
    if (markersTrack) {
      markersTrack.replaceChildren();
      (project.metadata.markers || []).forEach((m, mIdx) => {
        const pin = document.createElement("div");
        pin.className = "timeline-marker-pin";
        pin.style.left = `${m.time * zoomPixelsPerSecond - 4}px`;
        pin.title = `${m.label || "Marker"} (${formatTime(m.time)})`;
        pin.addEventListener("click", () => {
          currentTime = m.time;
          updatePlayheadPosition();
          renderCanvasFrame();
        });
        pin.addEventListener("contextmenu", (e) => {
          e.preventDefault();
          if (confirm(`Delete marker "${m.label || "Marker"}"?`)) {
            project.metadata.markers.splice(mIdx, 1);
            pushState();
            renderTimeline();
          }
        });
        markersTrack.append(pin);
      });
    }

    // 3. Render Track Headers & Track Rows
    trackHeaders.replaceChildren();
    rowsContainer.replaceChildren();

    const spacer = document.createElement("div");
    spacer.className = "track-header-spacer";
    spacer.innerHTML = `<span class="small font-mono text-muted ps-2" style="font-size:10px;">TRACKS (${(project.metadata.tracks || []).length})</span>`;
    trackHeaders.append(spacer);

    const tracks = project.metadata.tracks || DEFAULT_TRACKS;

    tracks.forEach((track) => {
      // Header item
      const hItem = document.createElement("div");
      hItem.className = "track-header-item";
      hItem.innerHTML = `
        <div class="track-title-wrap" title="${escapeHtml(track.name)}">
          <i class="bi ${track.icon}" style="color:${track.color};"></i>
          <span>${escapeHtml(track.name)}</span>
        </div>
        <div class="track-controls">
          <button type="button" class="btn-track-ctrl ${track.muted ? 'muted-ctrl' : ''}" data-track-action="mute" data-track-id="${track.id}" title="${track.muted ? 'Unmute Track' : 'Mute Track'}">
            <i class="bi bi-volume-${track.muted ? 'mute-fill' : 'up'}"></i>
          </button>
          <button type="button" class="btn-track-ctrl ${track.locked ? 'active-ctrl' : ''}" data-track-action="lock" data-track-id="${track.id}" title="${track.locked ? 'Unlock Track' : 'Lock Track'}">
            <i class="bi bi-${track.locked ? 'lock-fill' : 'unlock'}"></i>
          </button>
          <button type="button" class="btn-track-ctrl ${track.hidden ? 'hidden-ctrl' : ''}" data-track-action="hide" data-track-id="${track.id}" title="${track.hidden ? 'Show Track' : 'Hide Track'}">
            <i class="bi bi-${track.hidden ? 'eye-slash-fill' : 'eye'}"></i>
          </button>
        </div>
      `;

      // Wire track actions
      hItem.querySelectorAll("[data-track-action]").forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          const act = btn.dataset.trackAction;
          if (act === "mute") track.muted = !track.muted;
          else if (act === "lock") track.locked = !track.locked;
          else if (act === "hide") track.hidden = !track.hidden;
          pushState();
          renderTimeline();
          renderCanvasFrame();
          scheduleSave();
        });
      });

      trackHeaders.append(hItem);

      // Track Row
      const row = document.createElement("div");
      row.className = `timeline-track-row track-${track.type}`;
      row.id = `row_${track.id}`;
      row.dataset.trackId = track.id;

      // Allow dragging clips between compatible track rows
      row.addEventListener("dragover", (e) => e.preventDefault());
      row.addEventListener("drop", (e) => {
        e.preventDefault();
        const clipId = e.dataTransfer.getData("text/plain");
        const found = clips.find((c) => c.id === clipId);
        if (found) {
          found.style.track = track.id;
          pushState();
          renderTimeline();
          scheduleSave();
        }
      });

      rowsContainer.append(row);
    });

    // 4. Render Clips in their respective track rows
    clips.forEach((clip, index) => {
      const trackId = clip.style?.track || defaultTrackForType(clip.clip_type);
      let targetRow = $(`row_${trackId}`) || rowsContainer.firstElementChild;
      if (!targetRow) return;

      const card = document.createElement("div");
      const isSelected = selectedClipIndices.has(index);
      const isMulti = selectedClipIndices.size > 1 && isSelected;
      card.className = `timeline-clip-card type-${clip.clip_type} ${index === selectedClipIndex ? "active" : ""} ${isMulti ? "selected-multi" : ""}`;
      card.style.left = `${clip.start_time * zoomPixelsPerSecond}px`;
      card.style.width = `${Math.max(34, clip.duration * zoomPixelsPerSecond)}px`;
      card.draggable = true;

      // Waveform display for audio tracks
      if (clip.clip_type === "audio" || clip.clip_type === "voice" || clip.clip_type === "music" || clip.clip_type === "sfx") {
        const wfCanvas = document.createElement("canvas");
        wfCanvas.className = "clip-waveform-canvas";
        wfCanvas.width = Math.max(34, Math.round(clip.duration * zoomPixelsPerSecond));
        wfCanvas.height = 28;
        const matchingAsset = mediaAssets.find((a) => a.id === clip.style?.asset_id || a.url === clip.source_url);
        const peaks = matchingAsset?.waveform_peaks || clip.style?.waveform_peaks || [];
        drawWaveform(wfCanvas, clip.text, peaks);
        card.append(wfCanvas);
      }

      // Card Title
      const title = document.createElement("span");
      title.className = "clip-title-truncate";
      title.textContent = clip.text || (clip.clip_type === "video" ? "Video Clip" : clip.clip_type === "audio" ? "Audio Track" : "Text Layer");
      card.append(title);

      // Keyframe markers visualization on clip
      const kfMap = clip.style?.keyframes || {};
      const allKfTimes = new Set();
      Object.values(kfMap).forEach((arr) => {
        if (Array.isArray(arr)) arr.forEach((k) => allKfTimes.add(k.time));
      });
      allKfTimes.forEach((kt) => {
        const kDot = document.createElement("div");
        kDot.className = "clip-keyframe-marker";
        kDot.style.left = `${kt * zoomPixelsPerSecond}px`;
        kDot.title = `Keyframe at ${kt.toFixed(2)}s`;
        kDot.addEventListener("click", (e) => {
          e.stopPropagation();
          currentTime = clip.start_time + kt;
          updatePlayheadPosition();
          renderCanvasFrame();
        });
        card.append(kDot);
      });

      // Left & Right Trim Handles
      const leftHandle = document.createElement("div");
      leftHandle.className = "clip-trim-handle clip-trim-left";
      card.append(leftHandle);

      const rightHandle = document.createElement("div");
      rightHandle.className = "clip-trim-handle clip-trim-right";
      card.append(rightHandle);

      // Card Click & Dragging Logic
      card.addEventListener("dragstart", (e) => {
        e.dataTransfer.setData("text/plain", clip.id);
      });

      card.addEventListener("pointerdown", (e) => {
        if (e.target.classList.contains("clip-trim-handle") || e.target.classList.contains("clip-keyframe-marker")) return;
        const trackObj = (project.metadata.tracks || []).find((t) => t.id === clip.style?.track);
        if (clip.style?.locked || trackObj?.locked) {
          toast("Clip or track is locked", false);
          return;
        }

        if (e.shiftKey || e.ctrlKey) {
          if (selectedClipIndices.has(index)) selectedClipIndices.delete(index);
          else selectedClipIndices.add(index);
        } else {
          selectedClipIndices = new Set([index]);
          selectedClipIndex = index;
        }

        currentTime = clip.start_time;
        updatePlayheadPosition();
        renderTimeline();
        renderInspector();
        renderCanvasFrame();

        const startX = e.clientX;
        const initialStart = clip.start_time;

        const onMove = (mv) => {
          const dx = (mv.clientX - startX) / zoomPixelsPerSecond;
          let proposedStart = Math.max(0, initialStart + dx);

          // Magnetic Snapping Engine
          if (magneticSnapEnabled) {
            const snapPoints = [0, currentTime];
            clips.forEach((other, oIdx) => {
              if (oIdx !== index) {
                snapPoints.push(other.start_time);
                snapPoints.push(other.start_time + other.duration);
              }
            });
            (project.metadata.markers || []).forEach((m) => snapPoints.push(m.time));

            const snapThreshold = 10 / zoomPixelsPerSecond;
            let snapped = false;

            for (const sp of snapPoints) {
              // Snap clip start
              if (Math.abs(proposedStart - sp) < snapThreshold) {
                proposedStart = sp;
                showSnapLine(sp);
                snapped = true;
                break;
              }
              // Snap clip end
              if (Math.abs(proposedStart + clip.duration - sp) < snapThreshold) {
                proposedStart = sp - clip.duration;
                showSnapLine(sp);
                snapped = true;
                break;
              }
            }
            if (!snapped) hideSnapLine();
          }

          clip.start_time = Math.round(proposedStart * 10) / 10;
          card.style.left = `${clip.start_time * zoomPixelsPerSecond}px`;
          renderCanvasFrame();
          scheduleSave();
        };

        const onUp = () => {
          hideSnapLine();
          document.removeEventListener("pointermove", onMove);
          document.removeEventListener("pointerup", onUp);
          pushState();
          renderTimeline();
          renderInspector();
        };

        document.addEventListener("pointermove", onMove);
        document.addEventListener("pointerup", onUp);
      });

      // Left Trim Handle logic
      leftHandle.addEventListener("pointerdown", (e) => {
        e.stopPropagation();
        if (clip.style?.locked) return;
        const startX = e.clientX;
        const origStart = clip.start_time;
        const origDur = clip.duration;

        const onMove = (mv) => {
          const dx = (mv.clientX - startX) / zoomPixelsPerSecond;
          let newStart = Math.max(0, origStart + dx);
          let newDur = Math.max(0.2, origDur - dx);

          if (magneticSnapEnabled) {
            const snapPoints = [0, currentTime];
            clips.forEach((other, oIdx) => {
              if (oIdx !== index) snapPoints.push(other.start_time, other.start_time + other.duration);
            });
            const snapThreshold = 10 / zoomPixelsPerSecond;
            for (const sp of snapPoints) {
              if (Math.abs(newStart - sp) < snapThreshold) {
                newDur += (newStart - sp);
                newStart = sp;
                showSnapLine(sp);
                break;
              }
            }
          }

          clip.start_time = Math.round(newStart * 10) / 10;
          clip.duration = Math.round(newDur * 10) / 10;
          clip.trim_start = Math.max(0, (clip.trim_start || 0) + dx);
          renderTimeline();
          renderCanvasFrame();
          scheduleSave();
        };

        const onUp = () => {
          hideSnapLine();
          document.removeEventListener("pointermove", onMove);
          document.removeEventListener("pointerup", onUp);
          pushState();
        };

        document.addEventListener("pointermove", onMove);
        document.addEventListener("pointerup", onUp);
      });

      // Right Trim Handle logic
      rightHandle.addEventListener("pointerdown", (e) => {
        e.stopPropagation();
        if (clip.style?.locked) return;
        const startX = e.clientX;
        const origDur = clip.duration;

        const onMove = (mv) => {
          const dx = (mv.clientX - startX) / zoomPixelsPerSecond;
          let newDur = Math.max(0.2, origDur + dx);
          const currentEnd = clip.start_time + newDur;

          if (magneticSnapEnabled) {
            const snapPoints = [currentTime];
            clips.forEach((other, oIdx) => {
              if (oIdx !== index) snapPoints.push(other.start_time, other.start_time + other.duration);
            });
            const snapThreshold = 10 / zoomPixelsPerSecond;
            for (const sp of snapPoints) {
              if (Math.abs(currentEnd - sp) < snapThreshold) {
                newDur = sp - clip.start_time;
                showSnapLine(sp);
                break;
              }
            }
          }

          clip.duration = Math.max(0.2, Math.round(newDur * 10) / 10);
          renderTimeline();
          renderCanvasFrame();
          scheduleSave();
        };

        const onUp = () => {
          hideSnapLine();
          document.removeEventListener("pointermove", onMove);
          document.removeEventListener("pointerup", onUp);
          pushState();
        };

        document.addEventListener("pointermove", onMove);
        document.addEventListener("pointerup", onUp);
      });

      targetRow.append(card);
    });

    updatePlayheadPosition();
    renderKeyframeBar();
  }

  // Draw waveform on audio clip cards using real peaks or bounded procedural fallback
  function drawWaveform(canvasEl, seedText = "", peaks = []) {
    const wCtx = canvasEl.getContext("2d");
    if (!wCtx) return;
    const w = canvasEl.width;
    const h = canvasEl.height;
    wCtx.clearRect(0, 0, w, h);
    wCtx.fillStyle = "rgba(255, 255, 255, 0.4)";

    const barWidth = 2;
    const barGap = 1;
    const step = barWidth + barGap;
    const totalBars = Math.floor(w / step);

    if (Array.isArray(peaks) && peaks.length > 0) {
      for (let b = 0; b < totalBars; b++) {
        const peakIdx = Math.floor((b / totalBars) * peaks.length);
        const rawVal = typeof peaks[peakIdx] === "number" ? peaks[peakIdx] : 0.2;
        const normalized = Math.max(0.08, Math.min(1.0, rawVal));
        const barH = Math.max(3, normalized * (h - 6));
        wCtx.fillRect(b * step, (h - barH) / 2, barWidth, barH);
      }
      return;
    }

    // Graceful procedural fallback
    const seed = (seedText || "audio").split("").reduce((acc, c) => acc + c.charCodeAt(0), 42);
    for (let b = 0; b < totalBars; b++) {
      const pseudo = Math.abs(Math.sin((b + seed) * 0.45) * Math.cos(b * 0.12));
      const barH = Math.max(3, pseudo * (h - 6));
      wCtx.fillRect(b * step, (h - barH) / 2, barWidth, barH);
    }
  }

  function showSnapLine(timeSec) {
    const snap = $("timelineSnapLine");
    if (snap) {
      snap.style.display = "block";
      snap.style.left = `${timeSec * zoomPixelsPerSecond}px`;
    }
  }

  function hideSnapLine() {
    const snap = $("timelineSnapLine");
    if (snap) snap.style.display = "none";
  }

  function updatePlayheadPosition() {
    const playhead = $("timelinePlayhead");
    if (playhead) {
      playhead.style.left = `${currentTime * zoomPixelsPerSecond}px`;
    }
  }

  // =========================================================
  // KEYFRAME BAR DRAWER & EDITOR
  // =========================================================

  function renderKeyframeBar() {
    const bar = $("keyframeEditorBar");
    if (!bar) return;
    bar.style.display = showKeyframeBar ? "flex" : "none";
    if (!showKeyframeBar) return;

    const clip = clips[selectedClipIndex];
    const nameBadge = $("kfLayerName");
    if (nameBadge) {
      nameBadge.textContent = clip ? `${clip.clip_type.toUpperCase()}: ${clip.text || "Layer"}` : "No layer selected";
    }

    const container = $("keyframePointsContainer");
    if (!container || !clip) return;
    container.replaceChildren();

    const kfs = (clip.style?.keyframes && clip.style.keyframes[selectedKeyframeProp]) || [];
    kfs.forEach((k, kIdx) => {
      const dia = document.createElement("div");
      dia.className = `keyframe-diamond ${kIdx === selectedKeyframeIndex ? "active" : ""}`;
      dia.style.left = `${(clip.start_time + k.time) * zoomPixelsPerSecond - 5}px`;
      dia.title = `T: +${k.time.toFixed(2)}s | Val: ${k.val} | Ease: ${k.easing || "ease"}`;
      dia.addEventListener("click", () => {
        selectedKeyframeIndex = kIdx;
        currentTime = clip.start_time + k.time;
        updatePlayheadPosition();
        renderCanvasFrame();
        renderKeyframeBar();
        renderInspector();
      });
      container.append(dia);
    });
  }

  // =========================================================
  // SCENE RIBBON (Multi-Scene Sequencing)
  // =========================================================

  function renderSceneRibbon() {
    const track = $("sceneCardsTrack");
    if (!track) return;
    track.replaceChildren();

    const scenes = project.metadata.scenes || [];
    scenes.forEach((sc, idx) => {
      const card = document.createElement("div");
      card.className = `scene-card-item ${idx === activeSceneIndex ? "active" : ""}`;
      card.innerHTML = `
        <i class="bi bi-film"></i>
        <span>${escapeHtml(sc.name || `Scene ${idx + 1}`)}</span>
        <span class="scene-dur-badge">${sc.duration || 3}s</span>
        <div class="dropdown d-inline-block">
          <button class="btn btn-xs py-0 px-1 text-muted" type="button" data-bs-toggle="dropdown" onclick="event.stopPropagation()">
            <i class="bi bi-three-dots-vertical"></i>
          </button>
          <ul class="dropdown-menu dropdown-menu-dark dropdown-menu-end shadow">
            <li><a class="dropdown-item small" href="#" data-scene-action="rename" data-scene-index="${idx}"><i class="bi bi-pencil me-2"></i>Rename</a></li>
            <li><a class="dropdown-item small" href="#" data-scene-action="duplicate" data-scene-index="${idx}"><i class="bi bi-copy me-2"></i>Duplicate</a></li>
            <li><a class="dropdown-item small" href="#" data-scene-action="duration" data-scene-index="${idx}"><i class="bi bi-clock me-2"></i>Change Duration</a></li>
            <li><hr class="dropdown-divider"></li>
            <li><a class="dropdown-item small text-danger ${scenes.length <= 1 ? 'disabled' : ''}" href="#" data-scene-action="delete" data-scene-index="${idx}"><i class="bi bi-trash me-2"></i>Delete</a></li>
          </ul>
        </div>
      `;

      card.addEventListener("click", () => {
        activeSceneIndex = idx;
        renderSceneRibbon();
        let seekTime = 0;
        for (let i = 0; i < idx; i++) {
          seekTime += Number(scenes[i].duration || 0);
        }
        currentTime = seekTime;
        updatePlayheadPosition();
        renderCanvasFrame();
      });

      track.append(card);
    });

    track.querySelectorAll("[data-scene-action]").forEach((item) => {
      item.addEventListener("click", (e) => {
        e.preventDefault();
        const action = item.dataset.sceneAction;
        const sIdx = Number(item.dataset.sceneIndex);
        handleSceneAction(action, sIdx);
      });
    });
  }

  function handleSceneAction(action, sIdx) {
    const scenes = project.metadata.scenes;
    if (!scenes || !scenes[sIdx]) return;

    if (action === "rename") {
      const newName = prompt("Enter scene name:", scenes[sIdx].name || `Scene ${sIdx + 1}`);
      if (newName && newName.trim()) {
        scenes[sIdx].name = newName.trim();
        pushState();
        renderSceneRibbon();
        scheduleSave();
      }
    } else if (action === "duplicate") {
      const copy = JSON.parse(JSON.stringify(scenes[sIdx]));
      copy.id = `scene_${Date.now()}`;
      copy.name = `${copy.name} (Copy)`;
      scenes.splice(sIdx + 1, 0, copy);
      pushState();
      renderSceneRibbon();
      scheduleSave();
      toast("Scene duplicated");
    } else if (action === "duration") {
      const newDur = prompt("Enter scene duration in seconds:", scenes[sIdx].duration || 3);
      const val = parseFloat(newDur);
      if (!isNaN(val) && val >= 0.5) {
        scenes[sIdx].duration = val;
        pushState();
        renderSceneRibbon();
        renderTimeline();
        scheduleSave();
      }
    } else if (action === "delete") {
      if (scenes.length <= 1) {
        toast("Project must contain at least one scene", false);
        return;
      }
      scenes.splice(sIdx, 1);
      activeSceneIndex = Math.max(0, activeSceneIndex - 1);
      pushState();
      renderSceneRibbon();
      renderTimeline();
      scheduleSave();
      toast("Scene removed");
    }
  }

  function addScene() {
    const scenes = (project.metadata.scenes = project.metadata.scenes || []);
    const newIdx = scenes.length + 1;
    scenes.push({
      id: `scene_${Date.now()}`,
      name: `Scene ${newIdx}`,
      duration: 3.0,
      background: project.background_color || "#0F172A",
      transition: "fade"
    });
    activeSceneIndex = scenes.length - 1;
    pushState();
    renderSceneRibbon();
    renderTimeline();
    scheduleSave();
    toast(`Added Scene ${newIdx}`);
  }

  // =========================================================
  // CONTEXTUAL INSPECTOR (Full Professional Properties)
  // =========================================================

  function renderInspector() {
    const container = $("clipInspector");
    if (!container) return;

    const clip = clips[selectedClipIndex];
    if (!clip) {
      container.innerHTML = `
        <div class="inspector-section">
          <div class="inspector-title"><i class="bi bi-info-circle me-1"></i> Layer Inspector</div>
          <p class="small text-muted mb-0">Select any layer on the canvas or timeline to customize typography, positioning, keyframes, transitions, and filters.</p>
        </div>
      `;
      return;
    }

    const style = clip.style || {};
    const isText = clip.clip_type === "text" || clip.clip_type === "caption" || clip.clip_type === "overlay";
    const isAudio = clip.clip_type === "audio" || clip.clip_type === "voice" || clip.clip_type === "music" || clip.clip_type === "sfx";
    const isVideoOrImage = clip.clip_type === "video" || clip.clip_type === "image";
    const tracks = project.metadata.tracks || DEFAULT_TRACKS;

    const kfs = (style.keyframes && style.keyframes[selectedKeyframeProp]) || [];

    container.innerHTML = `
      <div class="inspector-section">
        <div class="d-flex justify-content-between align-items-center mb-2">
          <span class="badge bg-primary text-uppercase">${escapeHtml(clip.clip_type)} LAYER</span>
          <div class="d-flex gap-1">
            <button type="button" class="btn btn-xs btn-outline-secondary ${style.locked ? 'text-warning' : ''}" id="lockLayerBtn" title="${style.locked ? 'Unlock Layer' : 'Lock Layer'}">
              <i class="bi bi-${style.locked ? 'lock-fill' : 'unlock'}"></i>
            </button>
            <button type="button" class="btn btn-xs btn-outline-secondary ${style.hidden ? 'text-danger' : ''}" id="hideLayerBtn" title="${style.hidden ? 'Show Layer' : 'Hide Layer'}">
              <i class="bi bi-${style.hidden ? 'eye-slash-fill' : 'eye'}"></i>
            </button>
            <button type="button" class="btn btn-xs btn-outline-secondary" id="dupLayerBtn" title="Duplicate Layer (Ctrl+D)">
              <i class="bi bi-copy"></i>
            </button>
            <button type="button" class="btn btn-xs btn-outline-danger" id="deleteLayerBtn" title="Delete Layer (Del)">
              <i class="bi bi-trash"></i>
            </button>
          </div>
        </div>

        <!-- Track & Layer Placement -->
        <div class="mb-2">
          <span class="inspector-label">Track Assignment</span>
          <select class="inspector-select w-100" id="clipTrackSelect">
            ${tracks.map((t) => `<option value="${t.id}" ${style.track === t.id ? "selected" : ""}>${escapeHtml(t.name)} (${t.type})</option>`).join("")}
          </select>
        </div>

        ${isText ? `
          <label class="form-label small text-muted">Text Message</label>
          <textarea class="inspector-input w-100 mb-2" rows="2" id="clipTextInput">${escapeHtml(clip.text)}</textarea>
          
          <div class="row g-2 mb-2">
            <div class="col-6">
              <span class="inspector-label">Font Size</span>
              <input type="number" class="inspector-input w-100" id="clipFontSize" value="${style.font_size || 48}" min="12" max="180">
            </div>
            <div class="col-6">
              <span class="inspector-label">Color</span>
              <input type="color" class="color-picker-round w-100" id="clipColor" value="${style.color || '#FFFFFF'}">
            </div>
          </div>

          <div class="mb-2">
            <span class="inspector-label">Font Family</span>
            <select class="inspector-select w-100" id="clipFontFamily">
              <option value="Plus Jakarta Sans, sans-serif" ${style.font_family?.includes("Jakarta") ? "selected" : ""}>Jakarta Sans (Modern)</option>
              <option value="'Inter', sans-serif" ${style.font_family?.includes("Inter") ? "selected" : ""}>Inter (Clean)</option>
              <option value="'JetBrains Mono', monospace" ${style.font_family?.includes("Mono") ? "selected" : ""}>JetBrains Mono (Tech)</option>
              <option value="Impact, sans-serif" ${style.font_family?.includes("Impact") ? "selected" : ""}>Impact (Bold Promo)</option>
              <option value="Georgia, serif" ${style.font_family?.includes("Georgia") ? "selected" : ""}>Georgia (Editorial)</option>
            </select>
          </div>

          <!-- Text Motion Presets -->
          <div class="mb-2">
            <span class="inspector-label">Text Motion Preset</span>
            <select class="inspector-select w-100" id="clipTextMotion">
              <option value="pop" ${style.text_motion === "pop" ? "selected" : ""}>Pop & Bounce</option>
              <option value="typewriter" ${style.text_motion === "typewriter" ? "selected" : ""}>Typewriter</option>
              <option value="character" ${style.text_motion === "character" ? "selected" : ""}>Character Reveal</option>
              <option value="word" ${style.text_motion === "word" ? "selected" : ""}>Word Reveal</option>
              <option value="slide" ${style.text_motion === "slide" ? "selected" : ""}>Slide Up</option>
              <option value="fade" ${style.text_motion === "fade" ? "selected" : ""}>Soft Fade</option>
              <option value="scale" ${style.text_motion === "scale" ? "selected" : ""}>Scale Punch</option>
              <option value="bounce" ${style.text_motion === "bounce" ? "selected" : ""}>Bounce Overshoot</option>
            </select>
          </div>
        ` : isAudio ? `
          <label class="form-label small text-muted">Audio Title</label>
          <input type="text" class="inspector-input w-100 mb-2" id="clipTextInput" value="${escapeHtml(clip.text)}">
          <div class="inspector-slider-row">
            <span class="slider-label">Volume</span>
            <input type="range" class="inspector-range" id="clipVolume" min="0" max="2" step="0.05" value="${style.volume ?? 1.0}">
            <span class="slider-val" id="clipVolVal">${Math.round((style.volume ?? 1.0) * 100)}%</span>
          </div>
          <div class="row g-2 mb-2">
            <div class="col-6">
              <span class="inspector-label">Fade In</span>
              <input type="number" class="inspector-input w-100" id="clipFadeIn" value="${style.fade_in || 0}" step="0.1" min="0">
            </div>
            <div class="col-6">
              <span class="inspector-label">Fade Out</span>
              <input type="number" class="inspector-input w-100" id="clipFadeOut" value="${style.fade_out || 0}" step="0.1" min="0">
            </div>
          </div>
        ` : `
          <label class="form-label small text-muted">Layer Label</label>
          <input type="text" class="inspector-input w-100 mb-2" id="clipTextInput" value="${escapeHtml(clip.text)}">
          <div class="inspector-slider-row">
            <span class="slider-label">Opacity</span>
            <input type="range" class="inspector-range" id="clipOpacity" min="0" max="1" step="0.05" value="${style.opacity ?? 1.0}">
            <span class="slider-val">${Math.round((style.opacity ?? 1.0) * 100)}%</span>
          </div>
        `}
      </div>

      <!-- Animation Library (Entrance, Exit, Emphasis) -->
      <div class="inspector-section">
        <div class="inspector-title"><i class="bi bi-magic me-1"></i> Animation Library</div>
        <div class="mb-2">
          <span class="inspector-label">Entrance Animation</span>
          <select class="inspector-select w-100 mb-1" id="clipAnimInType">
            <option value="pop" ${style.animation_in?.type === "pop" ? "selected" : ""}>Pop</option>
            <option value="fade" ${style.animation_in?.type === "fade" ? "selected" : ""}>Fade</option>
            <option value="slide" ${style.animation_in?.type === "slide" ? "selected" : ""}>Slide</option>
            <option value="zoom" ${style.animation_in?.type === "zoom" ? "selected" : ""}>Zoom</option>
            <option value="bounce" ${style.animation_in?.type === "bounce" ? "selected" : ""}>Bounce</option>
            <option value="reveal" ${style.animation_in?.type === "reveal" ? "selected" : ""}>Reveal</option>
            <option value="wipe" ${style.animation_in?.type === "wipe" ? "selected" : ""}>Wipe</option>
            <option value="rotate" ${style.animation_in?.type === "rotate" ? "selected" : ""}>Rotate</option>
            <option value="blur" ${style.animation_in?.type === "blur" ? "selected" : ""}>Blur</option>
          </select>
          <div class="row g-2">
            <div class="col-6">
              <span class="inspector-label">Direction</span>
              <select class="inspector-select w-100" id="clipAnimInDir">
                <option value="from-bottom" ${style.animation_in?.direction === "from-bottom" ? "selected" : ""}>From Bottom</option>
                <option value="from-top" ${style.animation_in?.direction === "from-top" ? "selected" : ""}>From Top</option>
                <option value="from-left" ${style.animation_in?.direction === "from-left" ? "selected" : ""}>From Left</option>
                <option value="from-right" ${style.animation_in?.direction === "from-right" ? "selected" : ""}>From Right</option>
              </select>
            </div>
            <div class="col-6">
              <span class="inspector-label">Duration (s)</span>
              <input type="number" class="inspector-input w-100" id="clipAnimInDur" value="${style.animation_in?.duration || 0.5}" step="0.1" min="0.1">
            </div>
          </div>
        </div>

        <div class="mb-2 mt-2">
          <span class="inspector-label">Exit Animation</span>
          <select class="inspector-select w-100" id="clipAnimOutType">
            <option value="fade" ${style.animation_out?.type === "fade" ? "selected" : ""}>Fade</option>
            <option value="slide" ${style.animation_out?.type === "slide" ? "selected" : ""}>Slide</option>
            <option value="zoom" ${style.animation_out?.type === "zoom" ? "selected" : ""}>Zoom</option>
            <option value="wipe" ${style.animation_out?.type === "wipe" ? "selected" : ""}>Wipe</option>
            <option value="rotate" ${style.animation_out?.type === "rotate" ? "selected" : ""}>Rotate</option>
            <option value="blur" ${style.animation_out?.type === "blur" ? "selected" : ""}>Blur</option>
          </select>
        </div>

        <div class="mb-2">
          <span class="inspector-label">Emphasis Loop</span>
          <select class="inspector-select w-100" id="clipEmphasisType">
            <option value="none" ${style.emphasis?.type === "none" ? "selected" : ""}>None</option>
            <option value="pulse" ${style.emphasis?.type === "pulse" ? "selected" : ""}>Pulse</option>
            <option value="shake" ${style.emphasis?.type === "shake" ? "selected" : ""}>Shake</option>
            <option value="float" ${style.emphasis?.type === "float" ? "selected" : ""}>Float</option>
            <option value="bounce" ${style.emphasis?.type === "bounce" ? "selected" : ""}>Bounce</option>
          </select>
        </div>
      </div>

      <!-- Real Transitions -->
      <div class="inspector-section">
        <div class="inspector-title"><i class="bi bi-intersect me-1"></i> Transitions</div>
        <div class="row g-2 mb-2">
          <div class="col-7">
            <span class="inspector-label">Transition Style</span>
            <select class="inspector-select w-100" id="clipTransitionSelect">
              <option value="fade" ${clip.transition === "fade" ? "selected" : ""}>Fade</option>
              <option value="dissolve" ${clip.transition === "dissolve" ? "selected" : ""}>Dissolve</option>
              <option value="slide" ${clip.transition === "slide" ? "selected" : ""}>Slide</option>
              <option value="push" ${clip.transition === "push" ? "selected" : ""}>Push</option>
              <option value="wipe" ${clip.transition === "wipe" ? "selected" : ""}>Wipe</option>
              <option value="zoom" ${clip.transition === "zoom" ? "selected" : ""}>Zoom</option>
              <option value="blur" ${clip.transition === "blur" ? "selected" : ""}>Blur</option>
              <option value="flash" ${clip.transition === "flash" ? "selected" : ""}>Flash</option>
              <option value="spin" ${clip.transition === "spin" ? "selected" : ""}>Spin</option>
              <option value="glitch" ${clip.transition === "glitch" ? "selected" : ""}>Glitch</option>
            </select>
          </div>
          <div class="col-5">
            <span class="inspector-label">Duration</span>
            <input type="number" class="inspector-input w-100" id="clipTransDur" value="${style.transition_data?.duration || 0.5}" step="0.1" min="0.1">
          </div>
        </div>
      </div>

      <!-- Video & Filters -->
      ${isVideoOrImage ? `
        <div class="inspector-section">
          <div class="inspector-title"><i class="bi bi-camera-video me-1"></i> Video Controls & Filters</div>
          <div class="row g-2 mb-2">
            <div class="col-6">
              <span class="inspector-label">Playback Speed</span>
              <select class="inspector-select w-100" id="clipSpeed">
                <option value="0.5" ${style.speed === 0.5 ? "selected" : ""}>0.5x (Slow)</option>
                <option value="0.75" ${style.speed === 0.75 ? "selected" : ""}>0.75x</option>
                <option value="1.0" ${style.speed === 1.0 || !style.speed ? "selected" : ""}>1.0x (Normal)</option>
                <option value="1.25" ${style.speed === 1.25 ? "selected" : ""}>1.25x</option>
                <option value="1.5" ${style.speed === 1.5 ? "selected" : ""}>1.5x (Fast)</option>
                <option value="2.0" ${style.speed === 2.0 ? "selected" : ""}>2.0x</option>
              </select>
            </div>
            <div class="col-6">
              <span class="inspector-label">Rotation (deg)</span>
              <input type="number" class="inspector-input w-100" id="clipRotate" value="${style.rotation || 0}" step="15">
            </div>
          </div>

          <div class="inspector-slider-row">
            <span class="slider-label">Brightness</span>
            <input type="range" class="inspector-range" id="clipFilterBrightness" min="50" max="150" value="${style.filters?.brightness ?? 100}">
            <span class="slider-val">${style.filters?.brightness ?? 100}%</span>
          </div>
          <div class="inspector-slider-row">
            <span class="slider-label">Contrast</span>
            <input type="range" class="inspector-range" id="clipFilterContrast" min="50" max="150" value="${style.filters?.contrast ?? 100}">
            <span class="slider-val">${style.filters?.contrast ?? 100}%</span>
          </div>
          <div class="inspector-slider-row">
            <span class="slider-label">Saturation</span>
            <input type="range" class="inspector-range" id="clipFilterSaturate" min="0" max="200" value="${style.filters?.saturate ?? 100}">
            <span class="slider-val">${style.filters?.saturate ?? 100}%</span>
          </div>
          <div class="inspector-slider-row">
            <span class="slider-label">Blur</span>
            <input type="range" class="inspector-range" id="clipFilterBlur" min="0" max="20" value="${style.filters?.blur ?? 0}">
            <span class="slider-val">${style.filters?.blur ?? 0}px</span>
          </div>
        </div>
      ` : ""}

      <!-- Timing & Ordering -->
      <div class="inspector-section">
        <div class="inspector-title"><i class="bi bi-clock-history me-1"></i> Timing & Order</div>
        <div class="row g-2 mb-2">
          <div class="col-6">
            <span class="inspector-label">Start Time</span>
            <input type="number" class="inspector-input w-100" id="clipStartTime" value="${clip.start_time}" step="0.1" min="0">
          </div>
          <div class="col-6">
            <span class="inspector-label">Duration</span>
            <input type="number" class="inspector-input w-100" id="clipDuration" value="${clip.duration}" step="0.1" min="0.2">
          </div>
        </div>
        <div class="d-flex gap-1 mt-2">
          <button type="button" class="btn btn-xs btn-outline-secondary w-50" id="bringForwardBtn"><i class="bi bi-layer-forward me-1"></i>Forward</button>
          <button type="button" class="btn btn-xs btn-outline-secondary w-50" id="sendBackwardBtn"><i class="bi bi-layer-backward me-1"></i>Backward</button>
        </div>
      </div>
    `;

    // Wire Inspector Handlers
    $("clipTrackSelect")?.addEventListener("change", (e) => {
      clip.style.track = e.target.value;
      pushState();
      renderTimeline();
      scheduleSave();
    });

    $("clipTextInput")?.addEventListener("input", (e) => {
      clip.text = e.target.value;
      renderTimeline();
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipFontSize")?.addEventListener("change", (e) => {
      clip.style.font_size = Number(e.target.value) || 48;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipColor")?.addEventListener("change", (e) => {
      clip.style.color = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipFontFamily")?.addEventListener("change", (e) => {
      clip.style.font_family = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipTextMotion")?.addEventListener("change", (e) => {
      clip.style.text_motion = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipAnimInType")?.addEventListener("change", (e) => {
      clip.style.animation_in = clip.style.animation_in || {};
      clip.style.animation_in.type = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipAnimInDir")?.addEventListener("change", (e) => {
      clip.style.animation_in = clip.style.animation_in || {};
      clip.style.animation_in.direction = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipAnimInDur")?.addEventListener("change", (e) => {
      clip.style.animation_in = clip.style.animation_in || {};
      clip.style.animation_in.duration = Number(e.target.value) || 0.5;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipAnimOutType")?.addEventListener("change", (e) => {
      clip.style.animation_out = clip.style.animation_out || {};
      clip.style.animation_out.type = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipEmphasisType")?.addEventListener("change", (e) => {
      clip.style.emphasis = clip.style.emphasis || {};
      clip.style.emphasis.type = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipTransitionSelect")?.addEventListener("change", (e) => {
      clip.transition = e.target.value;
      clip.style.transition_data = clip.style.transition_data || {};
      clip.style.transition_data.type = e.target.value;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipTransDur")?.addEventListener("change", (e) => {
      clip.style.transition_data = clip.style.transition_data || {};
      clip.style.transition_data.duration = Number(e.target.value) || 0.5;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipSpeed")?.addEventListener("change", (e) => {
      clip.style.speed = parseFloat(e.target.value) || 1.0;
      scheduleSave();
    });

    $("clipRotate")?.addEventListener("change", (e) => {
      clip.style.rotation = parseFloat(e.target.value) || 0;
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipFilterBrightness")?.addEventListener("input", (e) => {
      clip.style.filters = clip.style.filters || {};
      clip.style.filters.brightness = parseInt(e.target.value);
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipFilterContrast")?.addEventListener("input", (e) => {
      clip.style.filters = clip.style.filters || {};
      clip.style.filters.contrast = parseInt(e.target.value);
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipFilterSaturate")?.addEventListener("input", (e) => {
      clip.style.filters = clip.style.filters || {};
      clip.style.filters.saturate = parseInt(e.target.value);
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipFilterBlur")?.addEventListener("input", (e) => {
      clip.style.filters = clip.style.filters || {};
      clip.style.filters.blur = parseInt(e.target.value);
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipVolume")?.addEventListener("input", (e) => {
      clip.style.volume = parseFloat(e.target.value);
      const vEl = $("clipVolVal");
      if (vEl) vEl.textContent = `${Math.round(clip.style.volume * 100)}%`;
      scheduleSave();
    });

    $("clipFadeIn")?.addEventListener("change", (e) => {
      clip.style.fade_in = parseFloat(e.target.value) || 0;
      scheduleSave();
    });

    $("clipFadeOut")?.addEventListener("change", (e) => {
      clip.style.fade_out = parseFloat(e.target.value) || 0;
      scheduleSave();
    });

    $("clipOpacity")?.addEventListener("input", (e) => {
      clip.style.opacity = parseFloat(e.target.value);
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipStartTime")?.addEventListener("change", (e) => {
      clip.start_time = Math.max(0, Number(e.target.value) || 0);
      renderTimeline();
      renderCanvasFrame();
      scheduleSave();
    });

    $("clipDuration")?.addEventListener("change", (e) => {
      clip.duration = Math.max(0.2, Number(e.target.value) || 3);
      renderTimeline();
      renderCanvasFrame();
      scheduleSave();
    });

    $("lockLayerBtn")?.addEventListener("click", () => {
      clip.style.locked = !clip.style.locked;
      renderInspector();
      scheduleSave();
      toast(clip.style.locked ? "Layer locked" : "Layer unlocked");
    });

    $("hideLayerBtn")?.addEventListener("click", () => {
      clip.style.hidden = !clip.style.hidden;
      renderInspector();
      renderCanvasFrame();
      scheduleSave();
      toast(clip.style.hidden ? "Layer hidden" : "Layer visible");
    });

    $("dupLayerBtn")?.addEventListener("click", duplicateSelectedClips);
    $("deleteLayerBtn")?.addEventListener("click", deleteSelectedClips);

    $("bringForwardBtn")?.addEventListener("click", () => {
      if (selectedClipIndex < clips.length - 1) {
        const temp = clips[selectedClipIndex];
        clips[selectedClipIndex] = clips[selectedClipIndex + 1];
        clips[selectedClipIndex + 1] = temp;
        selectedClipIndex++;
        pushState();
        renderTimeline();
        renderCanvasFrame();
        scheduleSave();
      }
    });

    $("sendBackwardBtn")?.addEventListener("click", () => {
      if (selectedClipIndex > 0) {
        const temp = clips[selectedClipIndex];
        clips[selectedClipIndex] = clips[selectedClipIndex - 1];
        clips[selectedClipIndex - 1] = temp;
        selectedClipIndex--;
        pushState();
        renderTimeline();
        renderCanvasFrame();
        scheduleSave();
      }
    });
  }

  // =========================================================
  // ACTIONS: ADD, SPLIT, DUPLICATE, DELETE, COPY, PASTE
  // =========================================================

  function addClip(type, text = "", extraStyle = {}) {
    const startTime = currentTime;
    const trackId = defaultTrackForType(type);
    const newClip = {
      id: `c_${Date.now()}`,
      clip_type: type,
      source_url: extraStyle.source_url || "",
      text: text || (type === "text" ? "Headline Overlay" : type === "graphic" ? "Graphic" : type === "video" ? "Video Clip" : type === "audio" ? "Audio Track" : "Image Layer"),
      start_time: Math.round(startTime * 10) / 10,
      duration: 3.0,
      trim_start: 0,
      order: clips.length,
      transition: "fade",
      style: Object.assign({
        track: trackId,
        z_index: clips.length,
        font_size: 48,
        color: "#FFFFFF",
        animation: "pop",
        animation_in: { type: "pop", duration: 0.5, direction: "from-bottom", delay: 0, easing: "ease-out" },
        animation_out: { type: "fade", duration: 0.4, direction: "to-top", delay: 0, easing: "ease-in" },
        emphasis: { type: "none" },
        transition_data: { type: "fade", duration: 0.5, direction: "left", easing: "ease" },
        text_motion: "pop",
        position: "center",
        x: 0.5,
        y: 0.5,
        scale: 1,
        rotation: 0,
        opacity: 1.0,
        blur: 0,
        locked: false,
        hidden: false,
        volume: 1.0,
        speed: 1.0,
        filters: { brightness: 100, contrast: 100, saturate: 100, blur: 0, sepia: 0, grayscale: 0, hue_rotate: 0, invert: 0 },
        keyframes: { x: [], y: [], scale: [], rotation: [], opacity: [], blur: [], volume: [] }
      }, extraStyle),
    };

    clips.push(newClip);
    selectedClipIndex = clips.length - 1;
    selectedClipIndices = new Set([selectedClipIndex]);
    pushState();
    renderTimeline();
    renderInspector();
    renderCanvasFrame();
    scheduleSave();
    toast(`Added ${type} layer`);
  }

  function splitClipAtPlayhead() {
    const clip = clips[selectedClipIndex];
    if (!clip) return;
    if (currentTime > clip.start_time + 0.15 && currentTime < clip.start_time + clip.duration - 0.15) {
      const oldDuration = clip.duration;
      const firstDur = currentTime - clip.start_time;
      const secondDur = oldDuration - firstDur;
      clip.duration = Math.round(firstDur * 10) / 10;

      const secondClip = JSON.parse(JSON.stringify(clip));
      secondClip.id = `c_${Date.now()}`;
      secondClip.start_time = Math.round(currentTime * 10) / 10;
      secondClip.duration = Math.round(secondDur * 10) / 10;
      secondClip.trim_start = (clip.trim_start || 0) + firstDur;
      clips.push(secondClip);

      pushState();
      renderTimeline();
      renderCanvasFrame();
      scheduleSave();
      toast("Clip split at playhead");
    } else {
      toast("Position playhead inside selected clip to split", false);
    }
  }

  function duplicateSelectedClips() {
    if (selectedClipIndices.size === 0) return;
    const newIndices = [];
    selectedClipIndices.forEach((idx) => {
      const orig = clips[idx];
      if (!orig) return;
      const copy = JSON.parse(JSON.stringify(orig));
      copy.id = `c_${Date.now()}_${Math.random().toString(36).substr(2, 4)}`;
      copy.start_time = Math.min(totalDuration(), orig.start_time + orig.duration);
      clips.push(copy);
      newIndices.push(clips.length - 1);
    });
    selectedClipIndex = newIndices[newIndices.length - 1];
    selectedClipIndices = new Set(newIndices);
    pushState();
    renderTimeline();
    renderInspector();
    renderCanvasFrame();
    scheduleSave();
    toast(`Duplicated ${newIndices.length} clip(s)`);
  }

  function deleteSelectedClips() {
    if (selectedClipIndices.size === 0) return;
    const sortedIndices = Array.from(selectedClipIndices).sort((a, b) => b - a);
    let deletedCount = 0;
    sortedIndices.forEach((idx) => {
      if (clips[idx] && !clips[idx].style?.locked) {
        clips.splice(idx, 1);
        deletedCount++;
      }
    });
    selectedClipIndex = Math.max(0, clips.length - 1);
    selectedClipIndices = new Set([selectedClipIndex]);
    pushState();
    renderTimeline();
    renderInspector();
    renderCanvasFrame();
    scheduleSave();
    toast(`Deleted ${deletedCount} layer(s)`);
  }

  function copySelectedClips() {
    if (selectedClipIndices.size === 0) return;
    internalClipboard = Array.from(selectedClipIndices).map((idx) => JSON.parse(JSON.stringify(clips[idx])));
    toast(`Copied ${internalClipboard.length} layer(s)`);
  }

  function pasteClips() {
    if (!internalClipboard.length) return;
    const minStart = Math.min(...internalClipboard.map((c) => c.start_time));
    const newIndices = [];
    internalClipboard.forEach((c) => {
      const copy = JSON.parse(JSON.stringify(c));
      copy.id = `c_${Date.now()}_${Math.random().toString(36).substr(2, 4)}`;
      const offset = copy.start_time - minStart;
      copy.start_time = Math.round((currentTime + offset) * 10) / 10;
      clips.push(copy);
      newIndices.push(clips.length - 1);
    });
    selectedClipIndex = newIndices[newIndices.length - 1];
    selectedClipIndices = new Set(newIndices);
    pushState();
    renderTimeline();
    renderInspector();
    renderCanvasFrame();
    scheduleSave();
    toast(`Pasted ${internalClipboard.length} layer(s)`);
  }

  // =========================================================
  // KEYFRAME ACTION HANDLERS
  // =========================================================

  function addKeyframeAtPlayhead() {
    const clip = clips[selectedClipIndex];
    if (!clip) return;
    const localTime = Math.max(0, Math.min(clip.duration, currentTime - clip.start_time));
    const prop = selectedKeyframeProp;
    const easing = $("kfEasingSelect")?.value || "ease";

    clip.style.keyframes = clip.style.keyframes || {};
    clip.style.keyframes[prop] = clip.style.keyframes[prop] || [];

    // Calculate current value to keyframe
    const currentVal = getInterpolatedValue(clip, prop, localTime);

    // Remove any existing keyframe very close to this time
    clip.style.keyframes[prop] = clip.style.keyframes[prop].filter((k) => Math.abs(k.time - localTime) > 0.05);

    clip.style.keyframes[prop].push({
      time: Math.round(localTime * 100) / 100,
      val: Math.round(currentVal * 100) / 100,
      easing: easing
    });
    clip.style.keyframes[prop].sort((a, b) => a.time - b.time);

    pushState();
    renderTimeline();
    renderKeyframeBar();
    renderCanvasFrame();
    scheduleSave();
    toast(`Keyframe added for ${prop.toUpperCase()} at +${localTime.toFixed(2)}s`);
  }

  function deleteSelectedKeyframe() {
    const clip = clips[selectedClipIndex];
    if (!clip || selectedKeyframeIndex === -1) return;
    const prop = selectedKeyframeProp;
    if (clip.style?.keyframes && clip.style.keyframes[prop]) {
      clip.style.keyframes[prop].splice(selectedKeyframeIndex, 1);
      selectedKeyframeIndex = -1;
      pushState();
      renderTimeline();
      renderKeyframeBar();
      renderCanvasFrame();
      scheduleSave();
      toast("Keyframe deleted");
    }
  }

  // =========================================================
  // BACKEND SAVE & PERSISTENCE
  // =========================================================

  function scheduleSave() {
    setDirty(true);
    clearTimeout(saveTimer);
    saveTimer = setTimeout(saveScene, 1200);
  }

  async function saveScene() {
    if (isSaving) return;
    isSaving = true;
    const statusNode = $("saveStatusPill");
    if (statusNode) {
      statusNode.className = "save-pill status-saving";
      statusNode.innerHTML = `<span class="spinner-border spinner-border-sm me-1" style="width:10px;height:10px;"></span> Saving...`;
    }

    try {
      const payload = {
        title: project.title,
        width: project.width,
        height: project.height,
        duration: totalDuration(),
        background_color: project.background_color,
        metadata: project.metadata,
        clips: clips.map((c, i) => ({
          clip_type: c.clip_type,
          source_url: c.source_url,
          text: c.text,
          start_time: c.start_time,
          duration: c.duration,
          trim_start: c.trim_start,
          style: c.style,
          order: i,
          transition: c.transition,
        })),
      };

      const res = await fetch(config.sceneUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": config.csrfToken || "",
        },
        credentials: "same-origin",
        body: JSON.stringify(payload),
      });

      if (!res.ok) throw new Error("Save returned non-200");
      const savedData = await res.json();
      isDirty = false;

      if (Array.isArray(savedData.clips)) {
        savedData.clips.forEach((sc, i) => {
          if (clips[i]) clips[i].id = sc.id;
        });
      }

      if (statusNode) {
        statusNode.className = "save-pill status-saved";
        statusNode.innerHTML = `<i class="bi bi-check2-circle"></i> <span class="save-text">Saved</span>`;
      }
    } catch (err) {
      console.error("Save error:", err);
      if (statusNode) {
        statusNode.className = "save-pill status-error";
        statusNode.innerHTML = `<i class="bi bi-exclamation-triangle"></i> <span class="save-text">Save failed</span>`;
      }
    } finally {
      isSaving = false;
    }
  }

  // =========================================================
  // VIDEO EXPORT ENGINE
  // =========================================================

  // =========================================================
  // COMMERCIAL RENDERING PIPELINE & EXPORT (PHASE 4)
  // =========================================================

  function exportVideo() {
    const exportModal = $("exportProgressModal");
    if (exportModal && window.bootstrap?.Modal) {
      // Reset modal state
      if ($("exportOptionsBox")) $("exportOptionsBox").style.display = "block";
      if ($("exportLiveProgressBox")) $("exportLiveProgressBox").style.display = "none";
      if ($("exportCompletedActions")) $("exportCompletedActions").style.display = "none";
      new window.bootstrap.Modal(exportModal).show();
    }
  }

  function startFfmpegBackgroundExport() {
    const fmt = $("exportFormatSelect")?.value || "mp4";
    const res = $("exportResolutionSelect")?.value || "1080p";
    const quality = $("exportQualitySelect")?.value || "standard";

    if ($("exportOptionsBox")) $("exportOptionsBox").style.display = "none";
    if ($("exportLiveProgressBox")) $("exportLiveProgressBox").style.display = "block";
    if ($("exportCompletedActions")) $("exportCompletedActions").style.display = "none";

    const statusTitle = $("exportStatusTitle");
    const statusText = $("exportStatusText");
    const progressEl = $("exportProgressBar");
    const statusBadge = $("exportStatusBadge");

    if (statusTitle) statusTitle.textContent = `Rendering ${fmt.toUpperCase()} (${res})`;
    if (statusText) statusText.textContent = "Submitting render job to worker...";
    if (progressEl) progressEl.style.width = "5%";
    if (statusBadge) statusBadge.textContent = "Queued in FFmpeg Engine";

    fetch(config.renderJobCreateUrl, {
      method: "POST",
      headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
      body: JSON.stringify({ format: fmt, resolution: res, quality: quality })
    })
    .then(r => r.json())
    .then(data => {
      if (data.job_id) {
        pollRenderJobProgress(data.job_id);
      } else {
        throw new Error(data.error || "Failed to create render job");
      }
    })
    .catch(err => {
      if (statusText) statusText.textContent = "Error: " + err.message;
      if (statusBadge) statusBadge.textContent = "Render Job Failed";
      toast("Rendering dispatch failed: " + err.message, false);
    });
  }

  function pollRenderJobProgress(jobId) {
    const statusTitle = $("exportStatusTitle");
    const statusText = $("exportStatusText");
    const progressEl = $("exportProgressBar");
    const statusBadge = $("exportStatusBadge");
    const downloadLink = $("exportDownloadLink");
    const completedActions = $("exportCompletedActions");

    const pollInterval = setInterval(() => {
      fetch(`${config.renderJobCreateUrl}${jobId}/`)
        .then(r => r.json())
        .then(data => {
          if (progressEl) progressEl.style.width = `${Math.max(5, data.progress)}%`;
          if (statusText) statusText.textContent = data.current_step || `Phase: ${data.status}`;
          if (statusBadge) statusBadge.textContent = `${data.status.toUpperCase()} (${data.progress}%)`;

          if (data.status === "completed") {
            clearInterval(pollInterval);
            if (progressEl) progressEl.style.width = "100%";
            if (statusTitle) statusTitle.textContent = "Rendering Complete!";
            if (statusText) statusText.textContent = `Successfully rendered in ${data.render_duration_seconds}s (${data.format.toUpperCase()} · ${(data.file_size_bytes / (1024*1024)).toFixed(2)} MB)`;
            if (statusBadge) statusBadge.textContent = "Production Ready";
            if (downloadLink && data.output_url) {
              downloadLink.href = data.output_url;
              downloadLink.download = `${(project.title || "video").replace(/[^a-z0-9_-]+/gi, "-")}.${data.format}`;
            }
            if (completedActions) completedActions.style.display = "flex";
            toast("FFmpeg render job complete! Ready to download.");
          } else if (data.status === "failed") {
            clearInterval(pollInterval);
            if (statusTitle) statusTitle.textContent = "Render Pipeline Failed";
            if (statusText) statusText.textContent = data.error_message || "Unknown rendering error";
            if (statusBadge) statusBadge.textContent = "Render Error";
            toast("Rendering job failed", false);
          }
        })
        .catch(() => {});
    }, 1200);
  }

  async function startFastClientExport() {
    pause();
    currentTime = 0;
    renderCanvasFrame();

    if ($("exportOptionsBox")) $("exportOptionsBox").style.display = "none";
    if ($("exportLiveProgressBox")) $("exportLiveProgressBox").style.display = "block";
    if ($("exportCompletedActions")) $("exportCompletedActions").style.display = "none";

    const progressEl = $("exportProgressBar");
    const statusText = $("exportStatusText");
    const statusTitle = $("exportStatusTitle");
    const statusBadge = $("exportStatusBadge");

    if (statusTitle) statusTitle.textContent = "Browser Live Capture";
    if (statusBadge) statusBadge.textContent = "Capturing Canvas Frames";
    if (progressEl) progressEl.style.width = "0%";
    if (statusText) statusText.textContent = "Initializing WebM media stream...";

    try {
      const stream = canvas.captureStream(30);
      let recorder;
      const options = { mimeType: "video/webm;codecs=vp9,opus" };
      if (MediaRecorder.isTypeSupported("video/webm;codecs=vp9,opus")) {
        recorder = new MediaRecorder(stream, options);
      } else if (MediaRecorder.isTypeSupported("video/webm")) {
        recorder = new MediaRecorder(stream, { mimeType: "video/webm" });
      } else {
        recorder = new MediaRecorder(stream);
      }

      const recordedChunks = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) recordedChunks.push(e.data);
      };

      const totalSec = totalDuration();
      const fps = 30;
      const totalFrames = Math.ceil(totalSec * fps);
      let frame = 0;

      recorder.start();

      await new Promise((resolve) => {
        const renderInterval = setInterval(() => {
          currentTime = frame / fps;
          renderCanvasFrame();
          updatePlayheadPosition();

          const pct = Math.round((frame / totalFrames) * 100);
          if (progressEl) progressEl.style.width = `${pct}%`;
          if (statusText) statusText.textContent = `Encoding frame ${frame} of ${totalFrames} (${pct}%)...`;

          frame++;
          if (frame > totalFrames) {
            clearInterval(renderInterval);
            recorder.stop();
            resolve();
          }
        }, 1000 / fps);
      });

      recorder.onstop = async () => {
        if (statusText) statusText.textContent = "Packaging video file...";
        const blob = new Blob(recordedChunks, { type: "video/webm" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${(project.title || "video").replace(/[^a-z0-9_-]+/gi, "-")}.webm`;
        a.click();
        URL.revokeObjectURL(url);

        await fetch(config.exportUrl, {
          method: "POST",
          headers: { "X-CSRFToken": config.csrfToken || "" },
          credentials: "same-origin",
        });

        toast("Video exported successfully!");
        if (statusTitle) statusTitle.textContent = "Export Complete!";
        if (statusText) statusText.textContent = "Downloaded to your device.";
        if ($("exportCompletedActions")) $("exportCompletedActions").style.display = "flex";
      };
    } catch (err) {
      console.error("Export error:", err);
      if (statusText) statusText.textContent = "Render error: " + err.message;
      toast("Video export error: " + err.message, false);
    }
  }

  // =========================================================
  // PLAYBACK TICK & CONTROLS
  // =========================================================

  function tick(timestamp) {
    if (!lastTimestamp) lastTimestamp = timestamp;
    const delta = (timestamp - lastTimestamp) / 1000;
    lastTimestamp = timestamp;

    if (isPlaying) {
      currentTime += delta;
      const maxDur = totalDuration();
      if (currentTime >= maxDur) {
        if (isLooping) {
          currentTime = 0;
        } else {
          pause();
          currentTime = maxDur;
        }
      }
      updatePlayheadPosition();
      renderCanvasFrame();
      syncTimelineAudio(true);
    }

    if (isPlaying) {
      animationFrameId = requestAnimationFrame(tick);
    }
  }

  function play() {
    if (isPlaying) return;
    isPlaying = true;
    lastTimestamp = null;
    const pBtn = $("playBtn");
    if (pBtn) pBtn.innerHTML = `<i class="bi bi-pause-fill"></i>`;
    syncTimelineAudio(true);
    animationFrameId = requestAnimationFrame(tick);
  }

  function pause() {
    isPlaying = false;
    const pBtn = $("playBtn");
    if (pBtn) pBtn.innerHTML = `<i class="bi bi-play-fill"></i>`;
    if (animationFrameId) {
      cancelAnimationFrame(animationFrameId);
      animationFrameId = null;
    }
    syncTimelineAudio(false);
  }

  function togglePlay() {
    if (isPlaying) pause();
    else play();
  }

  function refreshAll() {
    if (canvas) {
      canvas.width = project.width;
      canvas.height = project.height;
    }
    fitCanvasToStage();
    renderSceneRibbon();
    renderTimeline();
    renderInspector();
    renderCanvasFrame();
  }

  // =========================================================
  // EVENT BINDINGS & KEYBOARD SHORTCUTS
  // =========================================================

  function bindEvents() {
    // Project Title
    $("projectTitleInput")?.addEventListener("change", (e) => {
      project.title = e.target.value.trim() || "Untitled Reel";
      pushState();
      scheduleSave();
    });

    // Undo / Redo
    $("undoBtn")?.addEventListener("click", undo);
    $("redoBtn")?.addEventListener("click", redo);

    // Aspect Ratio Presets
    document.querySelectorAll(".aspect-ratio-selector button").forEach((btn) => {
      btn.addEventListener("click", () => setPreset(btn.dataset.preset));
    });

    // Viewport Controls
    $("toggleGridBtn")?.addEventListener("click", () => {
      showGrid = !showGrid;
      const el = $("canvasGridOverlay");
      if (el) el.style.display = showGrid ? "block" : "none";
      $("toggleGridBtn")?.classList.toggle("active", showGrid);
    });

    $("toggleSafeAreaBtn")?.addEventListener("click", () => {
      showSafeArea = !showSafeArea;
      const el = $("canvasSafeAreaOverlay");
      if (el) el.style.display = showSafeArea ? "block" : "none";
      $("toggleSafeAreaBtn")?.classList.toggle("active", showSafeArea);
    });

    $("canvasZoomIn")?.addEventListener("click", () => {
      viewportZoom = viewportZoom === "fit" ? 1.0 : Math.min(2.0, Number(viewportZoom) + 0.25);
      fitCanvasToStage();
    });
    $("canvasZoomOut")?.addEventListener("click", () => {
      viewportZoom = viewportZoom === "fit" ? 0.75 : Math.max(0.5, Number(viewportZoom) - 0.25);
      fitCanvasToStage();
    });
    $("canvasFitBtn")?.addEventListener("click", () => {
      viewportZoom = "fit";
      fitCanvasToStage();
    });
    $("canvasFullscreenBtn")?.addEventListener("click", () => {
      if (!document.fullscreenElement) $("stageViewport")?.requestFullscreen().catch(() => {});
      else document.exitFullscreen().catch(() => {});
    });

    // Transport Controls
    $("playBtn")?.addEventListener("click", togglePlay);
    $("jumpStartBtn")?.addEventListener("click", () => {
      pause();
      currentTime = 0;
      updatePlayheadPosition();
      renderCanvasFrame();
    });
    $("stepBackBtn")?.addEventListener("click", () => {
      pause();
      currentTime = Math.max(0, currentTime - 0.0333); // 1 frame
      updatePlayheadPosition();
      renderCanvasFrame();
    });
    $("stepForwardBtn")?.addEventListener("click", () => {
      pause();
      currentTime = Math.min(totalDuration(), currentTime + 0.0333); // 1 frame
      updatePlayheadPosition();
      renderCanvasFrame();
    });
    $("jumpEndBtn")?.addEventListener("click", () => {
      pause();
      currentTime = totalDuration();
      updatePlayheadPosition();
      renderCanvasFrame();
    });
    $("loopToggleBtn")?.addEventListener("click", () => {
      isLooping = !isLooping;
      $("loopToggleBtn")?.classList.toggle("active", isLooping);
    });

    // Scrubber Dragging on Ruler
    const ruler = $("timelineRuler");
    ruler?.addEventListener("pointerdown", (e) => {
      isDraggingPlayhead = true;
      const rect = ruler.getBoundingClientRect();
      const onMove = (mv) => {
        const x = mv.clientX - rect.left;
        currentTime = Math.max(0, Math.min(totalDuration(), x / zoomPixelsPerSecond));
        updatePlayheadPosition();
        renderCanvasFrame();
      };
      const onUp = () => {
        isDraggingPlayhead = false;
        document.removeEventListener("pointermove", onMove);
        document.removeEventListener("pointerup", onUp);
      };
      onMove(e);
      document.addEventListener("pointermove", onMove);
      document.addEventListener("pointerup", onUp);
    });

    // Scene Ribbon Add Button
    $("addSceneBtn")?.addEventListener("click", addScene);

    // Timeline Add Layer Buttons
    $("addTextBtn")?.addEventListener("click", () => addClip("text", "New Text Overlay"));
    $("addImageBtn")?.addEventListener("click", () => addClip("image", "Image Layer"));
    $("addVideoBtn")?.addEventListener("click", () => addClip("video", "Video Layer"));
    $("addGraphicBtn")?.addEventListener("click", () => addClip("graphic", "Graphic Shape", { shape: "box" }));
    $("addMusicBtn")?.addEventListener("click", (e) => { e.preventDefault(); addClip("audio", "Background Music", { track: "track_music_1" }); });
    $("addVoiceBtn")?.addEventListener("click", (e) => { e.preventDefault(); addClip("voice", "Voiceover Track", { track: "track_voice_1" }); });
    $("addSfxBtn")?.addEventListener("click", (e) => { e.preventDefault(); addClip("sfx", "Sound Effect", { track: "track_sfx_1" }); });
    $("addCaptionBtn")?.addEventListener("click", () => addClip("caption", "Auto Captions", { track: "track_caption_1" }));
    $("addCustomTextBtn")?.addEventListener("click", () => {
      const txt = $("captionText")?.value?.trim();
      if (!txt) {
        toast("Please enter text first", false);
        return;
      }
      addClip("text", txt, { track: "track_text_1", font_size: 48, color: "#FFFFFF" });
      $("captionText").value = "";
      toast("Text added to canvas!");
    });

    // Add Marker at Playhead
    $("addMarkerBtn")?.addEventListener("click", () => {
      const label = prompt("Enter marker label:", `Marker at ${formatTime(currentTime)}`);
      if (label && label.trim()) {
        project.metadata.markers = project.metadata.markers || [];
        project.metadata.markers.push({ time: Math.round(currentTime * 100) / 100, label: label.trim() });
        pushState();
        renderTimeline();
        scheduleSave();
        toast("Marker added");
      }
    });

    // Toggle Magnetic Snap
    $("toggleSnapBtn")?.addEventListener("click", () => {
      magneticSnapEnabled = !magneticSnapEnabled;
      $("toggleSnapBtn")?.classList.toggle("active", magneticSnapEnabled);
      toast(magneticSnapEnabled ? "Magnetic Snap Enabled" : "Magnetic Snap Disabled");
    });

    // Toggle Keyframe Bar
    $("toggleKeyframeBarBtn")?.addEventListener("click", () => {
      showKeyframeBar = !showKeyframeBar;
      $("toggleKeyframeBarBtn")?.classList.toggle("active", showKeyframeBar);
      renderKeyframeBar();
    });
    $("closeKeyframeBarBtn")?.addEventListener("click", () => {
      showKeyframeBar = false;
      $("toggleKeyframeBarBtn")?.classList.remove("active");
      renderKeyframeBar();
    });

    // Keyframe Property & Easing Selectors
    $("kfPropertySelect")?.addEventListener("change", (e) => {
      selectedKeyframeProp = e.target.value;
      selectedKeyframeIndex = -1;
      renderKeyframeBar();
    });

    $("addKeyframeAtPlayheadBtn")?.addEventListener("click", addKeyframeAtPlayhead);
    $("deleteSelectedKeyframeBtn")?.addEventListener("click", deleteSelectedKeyframe);

    // Timeline Zoom Controls
    $("timelineZoomIn")?.addEventListener("click", () => {
      zoomPixelsPerSecond = Math.min(240, zoomPixelsPerSecond + 20);
      $("timelineZoomVal").textContent = `${Math.round((zoomPixelsPerSecond / 80) * 100)}%`;
      renderTimeline();
    });
    $("timelineZoomOut")?.addEventListener("click", () => {
      zoomPixelsPerSecond = Math.max(30, zoomPixelsPerSecond - 20);
      $("timelineZoomVal").textContent = `${Math.round((zoomPixelsPerSecond / 80) * 100)}%`;
      renderTimeline();
    });

    // Split, Duplicate, Delete
    $("splitClipBtn")?.addEventListener("click", splitClipAtPlayhead);
    $("dupClipBtn")?.addEventListener("click", duplicateSelectedClips);
    $("deleteSelectedClipBtn")?.addEventListener("click", deleteSelectedClips);

    // Save, Share & Export
    $("saveReelBtn")?.addEventListener("click", () => {
      saveScene();
      toast("Saving project...");
    });
    $("exportReelBtn")?.addEventListener("click", exportVideo);
    $("startFastClientExportBtn")?.addEventListener("click", startFastClientExport);
    $("startFfmpegBackgroundExportBtn")?.addEventListener("click", startFfmpegBackgroundExport);

    $("shareProjectBtn")?.addEventListener("click", () => {
      if (window.bootstrap?.Modal) {
        new window.bootstrap.Modal($("shareProjectModal")).show();
      }
    });

    $("shareSendBtn")?.addEventListener("click", () => {
      const channel = $("shareChannel")?.value || "whatsapp";
      const rawRecipients = ($("shareRecipients")?.value || "").split(/[\n,]+/).map(r => r.trim()).filter(Boolean);
      const message = $("shareMessage")?.value || "";
      if (!rawRecipients.length) {
        toast("Please add at least one recipient", false);
        return;
      }
      const recipients = rawRecipients.map(r => ({ to: r }));
      toast(`Sending via ${channel}...`);
      fetch(config.shareUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ channel, recipients, message })
      })
      .then(r => r.json())
      .then(data => {
        const ok = data.results && data.results.some(r => r.ok);
        toast(ok ? `Shared successfully via ${channel}!` : `Share sent (${channel})`, true);
        if (window.bootstrap?.Modal) {
          const m = window.bootstrap.Modal.getInstance($("shareProjectModal"));
          if (m) m.hide();
        }
      })
      .catch(() => toast("Share request failed", false));
    });

    // Canvas Settings
    $("inspWidth")?.addEventListener("change", (e) => {
      project.width = parseInt(e.target.value) || 1080;
      refreshAll();
      scheduleSave();
    });
    $("inspHeight")?.addEventListener("change", (e) => {
      project.height = parseInt(e.target.value) || 1920;
      refreshAll();
      scheduleSave();
    });
    $("inspDuration")?.addEventListener("change", (e) => {
      project.duration = Math.max(1, parseFloat(e.target.value) || 6);
      renderTimeline();
      renderCanvasFrame();
      scheduleSave();
    });
    $("inspBg")?.addEventListener("input", (e) => {
      project.background_color = e.target.value;
      const hexEl = $("inspBgHex");
      if (hexEl) hexEl.textContent = project.background_color;
      renderCanvasFrame();
      scheduleSave();
    });

    // Keyboard Shortcuts: Space, Ctrl+Z, Ctrl+Shift+Z, Ctrl+C, Ctrl+V, Ctrl+D, Ctrl+S, Delete, Arrows
    document.addEventListener("keydown", (e) => {
      if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;

      // Space: Play/Pause
      if (e.code === "Space") {
        e.preventDefault();
        togglePlay();
      }

      // Ctrl + Z / Ctrl + Shift + Z / Ctrl + Y
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !e.shiftKey) {
        e.preventDefault();
        undo();
      }
      if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === "y" || (e.shiftKey && e.key.toLowerCase() === "z"))) {
        e.preventDefault();
        redo();
      }

      // Ctrl + C / Ctrl + V
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "c") {
        e.preventDefault();
        copySelectedClips();
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") {
        e.preventDefault();
        pasteClips();
      }

      // Ctrl + D: Duplicate
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "d") {
        e.preventDefault();
        duplicateSelectedClips();
      }

      // Ctrl + S: Save
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        saveScene();
        toast("Project saved");
      }

      // S key: Split at playhead
      if (e.key.toLowerCase() === "s" && !e.ctrlKey && !e.metaKey) {
        e.preventDefault();
        splitClipAtPlayhead();
      }

      // Delete / Backspace
      if (e.code === "Delete" || e.code === "Backspace") {
        e.preventDefault();
        deleteSelectedClips();
      }

      // Arrow keys move a selected unlocked layer.  When no layer is selected
      // they retain their original frame-seek behaviour.
      if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.code)) {
        e.preventDefault();
        const selected = clips[selectedClipIndex];
        if (selected && !selected.style?.locked) {
          const nudge = e.shiftKey ? 0.05 : 0.01;
          selected.style.x = Math.max(0.05, Math.min(0.95, Number(selected.style.x ?? 0.5) + (e.code === "ArrowLeft" ? -nudge : e.code === "ArrowRight" ? nudge : 0)));
          selected.style.y = Math.max(0.05, Math.min(0.95, Number(selected.style.y ?? 0.5) + (e.code === "ArrowUp" ? -nudge : e.code === "ArrowDown" ? nudge : 0)));
          pushState();
          renderCanvasFrame();
          renderInspector();
          scheduleSave();
        } else if (e.code === "ArrowLeft" || e.code === "ArrowRight") {
          pause();
          const step = e.shiftKey ? (10 / 30) : (1 / 30);
          currentTime = Math.max(0, Math.min(totalDuration(), currentTime + (e.code === "ArrowLeft" ? -step : step)));
          updatePlayheadPosition();
          renderCanvasFrame();
        }
      }

      // F: Toggle Fullscreen
      if (e.key.toLowerCase() === "f" && !e.ctrlKey && !e.metaKey) {
        e.preventDefault();
        if (!document.fullscreenElement) $("stageViewport")?.requestFullscreen().catch(() => {});
        else document.exitFullscreen().catch(() => {});
      }

      // Ctrl + [: Toggle Left Tools Panel
      if ((e.ctrlKey || e.metaKey) && e.key === "[") {
        e.preventDefault();
        toggleLeftDrawer();
      }

      // Ctrl + ]: Toggle Right Properties Panel
      if ((e.ctrlKey || e.metaKey) && e.key === "]") {
        e.preventDefault();
        toggleInspector();
      }

      // Ctrl + T: Toggle Timeline Shell
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "t") {
        e.preventDefault();
        toggleTimelineShell();
      }
    });

    // Beginner vs Advanced Mode Toggle Buttons
    $("beginnerModeBtn")?.addEventListener("click", () => setStudioMode("beginner"));
    $("advancedModeBtn")?.addEventListener("click", () => setStudioMode("advanced"));

    // Collapsible Panels Toggle Buttons
    $("toggleLeftDrawerBtn")?.addEventListener("click", toggleLeftDrawer);
    $("toggleInspectorBtn")?.addEventListener("click", toggleInspector);
    $("toggleTimelineShellBtn")?.addEventListener("click", toggleTimelineShell);

    // Window Resize with Canvas Auto-Fit
    window.addEventListener("resize", () => {
      fitCanvasToStage();
    });

    // Direct Canvas Dragging of Layers
    const selectionBox = $("layerSelectionBox");
    if (selectionBox && canvasContainer) {
      selectionBox.addEventListener("pointerdown", (e) => {
        const clip = clips[selectedClipIndex];
        if (!clip || clip.style?.locked) return;

        const startClientX = e.clientX;
        const startClientY = e.clientY;
        const origNormX = clip.style.x ?? 0.5;
        const origNormY = clip.style.y ?? 0.5;
        const cW = canvasContainer.clientWidth;
        const cH = canvasContainer.clientHeight;

        const onMove = (mv) => {
          const dx = (mv.clientX - startClientX) / cW;
          const dy = (mv.clientY - startClientY) / cH;
          let newX = origNormX + dx;
          let newY = origNormY + dy;

          // Center snap
          const guideX = $("guideCenterX");
          const guideY = $("guideCenterY");
          if (Math.abs(newX - 0.5) < 0.02) {
            newX = 0.5;
            if (guideX) guideX.style.opacity = "1";
          } else if (guideX) guideX.style.opacity = "0";

          if (Math.abs(newY - 0.5) < 0.02) {
            newY = 0.5;
            if (guideY) guideY.style.opacity = "1";
          } else if (guideY) guideY.style.opacity = "0";

          clip.style.x = Math.max(0.05, Math.min(0.95, newX));
          clip.style.y = Math.max(0.05, Math.min(0.95, newY));
          renderCanvasFrame();
        };

        const onUp = () => {
          document.removeEventListener("pointermove", onMove);
          document.removeEventListener("pointerup", onUp);
          const guideX = $("guideCenterX");
          const guideY = $("guideCenterY");
          if (guideX) guideX.style.opacity = "0";
          if (guideY) guideY.style.opacity = "0";
          pushState();
          scheduleSave();
        };

        document.addEventListener("pointermove", onMove);
        document.addEventListener("pointerup", onUp);
      });
    }

    // Direct Canvas Click Selection
    canvas?.addEventListener("pointerdown", (e) => {
      const rect = canvas.getBoundingClientRect();
      const scaleX = canvas.width / rect.width;
      const scaleY = canvas.height / rect.height;
      const clickX = (e.clientX - rect.left) * scaleX;
      const clickY = (e.clientY - rect.top) * scaleY;

      const activeClips = clips
        .map((c, idx) => ({ c, idx }))
        .filter(({ c }) => currentTime >= c.start_time && currentTime < c.start_time + c.duration && !c.style?.hidden);

      let foundIndex = -1;
      for (let i = activeClips.length - 1; i >= 0; i--) {
        const { c, idx } = activeClips[i];
        const clipX = (c.style.x ?? 0.5) * canvas.width;
        const clipY = (c.style.y ?? 0.5) * canvas.height;
        const dist = Math.hypot(clickX - clipX, clickY - clipY);
        if (dist < 180) {
          foundIndex = idx;
          break;
        }
      }

      if (foundIndex !== -1) {
        selectedClipIndex = foundIndex;
        selectedClipIndices = new Set([foundIndex]);
        renderTimeline();
        renderInspector();
        renderCanvasFrame();
      }
    });

    // Initialize Drawers
    initDrawerTabs();
    initUploadAndMedia();
    initElementsTab();
    initBrandKits();
    initTemplates();
    initAiAssistant();
    initProductSearch();
  }

  // =========================================================
  // DRAWER TABS & ASSET LOADERS
  // =========================================================

  function initDrawerTabs() {
    const tabs = ["mediaTab", "templatesTab", "textTab", "audioTab", "elementsTab", "brandTab", "captionsTab", "aiVisualTab", "effectsTab", "aiTab", "dbTab", "crmTab", "adsTab", "versionsTab", "thumbnailTab", "publishTab", "automationTab"];
    document.querySelectorAll(".drawer-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".drawer-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        const tabName = tab.dataset.tab;
        tabs.forEach((id) => {
          const el = $(id);
          if (el) el.style.display = "none";
        });
        const targetId = tabName === "ai-visual" ? "aiVisualTab" : tabName + "Tab";
        const target = $(targetId);
        if (target) target.style.display = "";

        if (tabName === "templates") loadTemplates();
        if (tabName === "brand") loadBrandKits();
        if (tabName === "db") loadProducts("");
        if (tabName === "audio") window._loadAudioList?.();
        if (tabName === "crm") {
          window._loadContacts?.();
          window._loadCrmRecords?.();
        }
        if (tabName === "ads") window._loadCampaigns?.();
        if (tabName === "versions") window._loadVersions?.();
        if (tabName === "publish") window._loadSocialPublish?.();
        if (tabName === "automation") window._loadAutomationProducts?.();
      });
    });
  }

  function initUploadAndMedia() {
    const dropZone = $("dropZone");
    const fileInput = $("fileInput");
    if (dropZone && fileInput) {
      dropZone.addEventListener("click", () => fileInput.click());
      dropZone.addEventListener("dragover", (e) => { e.preventDefault(); dropZone.classList.add("hover"); });
      dropZone.addEventListener("dragleave", () => dropZone.classList.remove("hover"));
      dropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("hover");
        uploadFiles(e.dataTransfer.files);
      });
      fileInput.addEventListener("change", (e) => uploadFiles(e.target.files));
    }
    loadMediaAssets();
  }

  function formatAssetSize(size) {
    const bytes = Number(size || 0);
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function insertAsset(asset) {
    const clipType = asset.asset_type === "audio" ? "audio" : asset.asset_type;
    const track = clipType === "audio" ? "track_music_1" : defaultTrackForType(clipType);
    addClip(clipType, asset.name, {
      track,
      source_url: asset.url,
      asset_id: asset.id,
      duration: asset.duration || (clipType === "image" ? 3 : 6),
    });
  }

  let mediaFilterType = "all";
  let mediaFilterQuery = "";
  const selectedMediaIds = new Set();

  function updateMediaBulkBar() {
    const bar = $("mediaBulkBar");
    const countEl = $("mediaSelectedCount");
    if (!bar) return;
    const count = selectedMediaIds.size;
    if (count > 0) {
      bar.style.setProperty("display", "flex", "important");
      if (countEl) countEl.textContent = `${count} selected`;
    } else {
      bar.style.setProperty("display", "none", "important");
    }
  }

  function renameMediaAsset(asset) {
    const newName = prompt("Rename asset:", asset.name);
    if (!newName || !newName.trim() || newName.trim() === asset.name) return;
    fetch(config.assetsUrl, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": config.csrfToken,
      },
      body: JSON.stringify({ asset_id: asset.id, name: newName.trim() }),
    })
      .then((res) => res.json())
      .then((data) => {
        if (data.id) {
          asset.name = data.name;
          renderMediaAssets();
          toast("Asset renamed successfully.");
        } else {
          toast(data.error || "Rename failed", false);
        }
      })
      .catch(() => toast("Failed to rename asset", false));
  }

  function deleteMediaAsset(asset) {
    if (!confirm(`Delete "${asset.name}"? This cannot be undone.`)) return;
    fetch(`${config.assetsUrl}?asset_id=${asset.id}`, {
      method: "DELETE",
      headers: { "X-CSRFToken": config.csrfToken },
    })
      .then((res) => res.json())
      .then((data) => {
        if (data.status === "deleted") {
          mediaAssets = mediaAssets.filter((a) => a.id !== asset.id);
          selectedMediaIds.delete(asset.id);
          renderMediaAssets();
          updateMediaBulkBar();
          toast("Asset deleted.");
        } else {
          toast(data.error || "Cannot delete asset", false);
        }
      })
      .catch(() => toast("Failed to delete asset", false));
  }

  function executeBulkDelete() {
    const ids = Array.from(selectedMediaIds);
    if (!ids.length) return;
    if (!confirm(`Permanently delete ${ids.length} selected asset(s)? Assets in use by clips or templates will be preserved safely.`)) return;

    fetch(config.assetsUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": config.csrfToken,
      },
      body: JSON.stringify({
        action: "bulk_delete",
        confirm: true,
        asset_ids: ids,
      }),
    })
      .then((res) => res.json())
      .then((data) => {
        if (data.status === "deleted") {
          const removedSet = new Set(ids);
          mediaAssets = mediaAssets.filter((a) => !removedSet.has(a.id));
          selectedMediaIds.clear();
          renderMediaAssets();
          updateMediaBulkBar();
          toast(`${data.count} asset(s) deleted.`);
        } else if (data.blocked) {
          toast(`Cannot delete: ${data.blocked.join(", ")} are in use by project clips/templates.`, false);
        } else {
          toast(data.error || "Bulk delete failed", false);
        }
      })
      .catch(() => toast("Failed to perform bulk delete", false));
  }

  function renderMediaAssets() {
    const list = $("mediaList");
    const count = $("mediaCount");
    if (!list) return;

    const filtered = mediaAssets.filter((asset) => {
      if (mediaFilterType !== "all" && asset.asset_type !== mediaFilterType) return false;
      if (mediaFilterQuery && !asset.name.toLowerCase().includes(mediaFilterQuery.toLowerCase())) return false;
      return true;
    });

    if (count) count.textContent = String(filtered.length);
    list.replaceChildren();

    if (!filtered.length) {
      const empty = document.createElement("div");
      empty.className = "small text-muted text-center py-3";
      empty.textContent = mediaAssets.length ? "No media matches your filter." : "No uploaded media yet. Upload an image, video, or audio to begin.";
      list.appendChild(empty);
      return;
    }

    filtered.forEach((asset) => {
      const isSelected = selectedMediaIds.has(asset.id);
      const card = document.createElement("article");
      card.className = `media-library-card ${isSelected ? "selected" : ""}`;

      // Selection Checkbox
      const check = document.createElement("input");
      check.type = "checkbox";
      check.className = "media-library-card-check";
      check.checked = isSelected;
      check.title = "Select for bulk action";
      check.addEventListener("change", (e) => {
        e.stopPropagation();
        if (check.checked) {
          selectedMediaIds.add(asset.id);
        } else {
          selectedMediaIds.delete(asset.id);
        }
        card.classList.toggle("selected", check.checked);
        updateMediaBulkBar();
      });
      card.appendChild(check);

      // Preview Element
      const preview = document.createElement(asset.asset_type === "video" ? "video" : asset.asset_type === "audio" ? "div" : "img");
      preview.className = "media-library-preview";
      if (asset.asset_type === "video") {
        preview.src = asset.thumbnail_url || asset.url;
        preview.muted = true;
        preview.preload = "metadata";
      } else if (asset.asset_type === "image") {
        preview.src = asset.thumbnail_url || asset.url;
        preview.alt = asset.name;
        preview.loading = "lazy";
      } else {
        preview.classList.add("media-library-audio");
        preview.innerHTML = '<i class="bi bi-music-note-beamed"></i>';
      }

      // Title & Rename Action
      const title = document.createElement("div");
      title.className = "media-library-title";

      const titleText = document.createElement("span");
      titleText.className = "media-library-title-text";
      titleText.textContent = asset.name;
      titleText.title = asset.name;

      const actionsWrap = document.createElement("div");
      actionsWrap.className = "d-flex gap-1";

      const renameBtn = document.createElement("button");
      renameBtn.type = "button";
      renameBtn.className = "media-library-rename-btn";
      renameBtn.innerHTML = '<i class="bi bi-pencil"></i>';
      renameBtn.title = "Rename asset";
      renameBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        renameMediaAsset(asset);
      });

      const singleDelBtn = document.createElement("button");
      singleDelBtn.type = "button";
      singleDelBtn.className = "media-library-rename-btn text-danger";
      singleDelBtn.innerHTML = '<i class="bi bi-trash"></i>';
      singleDelBtn.title = "Delete asset";
      singleDelBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        deleteMediaAsset(asset);
      });

      actionsWrap.append(renameBtn, singleDelBtn);
      title.append(titleText, actionsWrap);

      const meta = document.createElement("div");
      meta.className = "media-library-meta";
      meta.textContent = `${asset.asset_type} · ${formatAssetSize(asset.size)}${asset.duration ? ` · ${Math.round(asset.duration)}s` : ""}`;

      let waveform = null;
      if (asset.asset_type === "audio" && Array.isArray(asset.waveform_peaks) && asset.waveform_peaks.length) {
        waveform = document.createElement("div");
        waveform.className = "media-library-waveform";
        waveform.setAttribute("aria-label", "Audio waveform preview");
        asset.waveform_peaks.slice(0, 48).forEach((peak) => {
          const bar = document.createElement("i");
          bar.style.height = `${Math.max(12, Math.min(100, Number(peak || 0) * 100))}%`;
          waveform.appendChild(bar);
        });
      }

      const add = document.createElement("button");
      add.type = "button";
      add.className = "btn btn-sm btn-primary w-100";
      add.innerHTML = '<i class="bi bi-plus-lg me-1"></i>Add to project';
      add.addEventListener("click", () => insertAsset(asset));

      card.append(preview, title, meta);
      if (waveform) card.appendChild(waveform);
      card.appendChild(add);
      list.appendChild(card);
    });
  }

  function initMediaToolbar() {
    const searchInput = $("mediaSearchInput");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        mediaFilterQuery = e.target.value.trim();
        renderMediaAssets();
      });
    }

    document.querySelectorAll(".media-filter-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".media-filter-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        mediaFilterType = btn.dataset.type || "all";
        renderMediaAssets();
      });
    });

    const selectAllBtn = $("mediaSelectAllBtn");
    if (selectAllBtn) {
      selectAllBtn.addEventListener("click", () => {
        const filtered = mediaAssets.filter((asset) => {
          if (mediaFilterType !== "all" && asset.asset_type !== mediaFilterType) return false;
          if (mediaFilterQuery && !asset.name.toLowerCase().includes(mediaFilterQuery.toLowerCase())) return false;
          return true;
        });
        const allSelected = filtered.length > 0 && filtered.every((a) => selectedMediaIds.has(a.id));
        if (allSelected) {
          filtered.forEach((a) => selectedMediaIds.delete(a.id));
        } else {
          filtered.forEach((a) => selectedMediaIds.add(a.id));
        }
        renderMediaAssets();
        updateMediaBulkBar();
      });
    }

    const bulkDeleteBtn = $("mediaBulkDeleteBtn");
    if (bulkDeleteBtn) {
      bulkDeleteBtn.addEventListener("click", executeBulkDelete);
    }
  }

  function loadMediaAssets() {
    if (!config.assetsUrl) return;
    initMediaToolbar();
    fetch(config.assetsUrl, { credentials: "same-origin" })
      .then((res) => {
        if (!res.ok) throw new Error("Media library unavailable");
        return res.json();
      })
      .then((data) => {
        mediaAssets = Array.isArray(data.assets) ? data.assets : [];
        renderMediaAssets();
      })
      .catch(() => {
        const list = $("mediaList");
        if (list) list.textContent = "Unable to load uploaded media.";
      });
  }

  function uploadFiles(files) {
    if (!config.uploadUrl || !files.length) return;
    for (const file of files) {
      const formData = new FormData();
      formData.append("file", file);
      toast(`Uploading ${file.name}...`);
      fetch(config.uploadUrl, {
        method: "POST",
        body: formData,
        headers: { "X-CSRFToken": config.csrfToken },
      })
      .then((r) => r.json())
      .then((data) => {
        if (data.url && data.id) {
          mediaAssets.unshift(data);
          renderMediaAssets();
          insertAsset(data);
          requestAssetDerivatives(data);
          toast(`${data.name} uploaded and added to the project.`);
        } else {
          toast(data.error || "Upload failed", false);
        }
      })
      .catch(() => toast("Upload failed", false));
    }
  }

  function requestAssetDerivatives(asset) {
    if (!config.assetDerivativeUrl || !asset || asset.asset_type === "image") return;
    fetch(config.assetDerivativeUrl.replace("ASSET_ID", String(asset.id)), {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": config.csrfToken },
    })
      .then((response) => response.ok ? response.json() : null)
      .then((updated) => {
        if (!updated || !updated.id) return;
        const index = mediaAssets.findIndex((item) => item.id === updated.id);
        if (index >= 0) mediaAssets[index] = updated;
        renderMediaAssets();
      })
      // Failure is intentionally non-fatal: browser-native previews still work.
      .catch(() => {});
  }

  function initElementsTab() {
    document.querySelectorAll(".element-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        addClip("graphic", btn.textContent.trim(), { shape: "box", color: "#ec4899" });
      });
    });
    document.querySelectorAll(".element-shape").forEach((btn) => {
      btn.addEventListener("click", () => {
        const shape = btn.dataset.shape || "box";
        addClip("graphic", shape.toUpperCase(), { shape: shape, color: "#6366f1" });
      });
    });
  }

  function initBrandKits() {
    loadBrandKits();
  }

  function loadBrandKits() {
    const list = $("brandKitList");
    if (!list || !config.brandKitsUrl) return;
    fetch(config.brandKitsUrl)
      .then((r) => r.json())
      .then((data) => {
        list.innerHTML = "";
        if (!data.brand_kits || !data.brand_kits.length) {
          list.innerHTML = `<small class="text-muted p-2 d-block">No brand kits configured yet. Add one in Content Studio.</small>`;
          return;
        }
        data.brand_kits.forEach((kit) => {
          const card = document.createElement("div");
          card.className = "brand-kit-card";
          card.innerHTML = `
            <div class="fw-bold small text-white">${escapeHtml(kit.name || "Brand Kit")}</div>
            <div class="small text-muted">${escapeHtml(kit.business_name || "")}</div>
            <div class="brand-swatches">
              <div class="brand-swatch" style="background:${kit.primary_color || "#000"};"></div>
              <div class="brand-swatch" style="background:${kit.secondary_color || "#FFF"};"></div>
              <div class="brand-swatch" style="background:${kit.accent_color || "#2563EB"};"></div>
            </div>
            <button class="btn btn-xs btn-outline-primary w-100 mt-2">Apply Brand Palette</button>
          `;
          card.querySelector("button").addEventListener("click", () => {
            project.background_color = kit.primary_color || project.background_color;
            $("inspBg").value = project.background_color;
            if (clips[selectedClipIndex]) {
              clips[selectedClipIndex].style.color = kit.secondary_color || "#FFF";
              clips[selectedClipIndex].style.font_family = kit.font_family || "Plus Jakarta Sans";
            }
            pushState();
            renderCanvasFrame();
            renderInspector();
            scheduleSave();
            toast(`Applied ${kit.name} brand kit`);
          });
          list.appendChild(card);
        });
      })
      .catch(() => {});
  }

  let allFetchedTemplates = [];
  let activeTemplateCategory = "all";
  let activeTemplateAspect = "all";
  let activeTemplateSearch = "";
  let pendingPersonalizeTemplate = null;

  function initTemplates() {
    $("saveAsTemplateBtn")?.addEventListener("click", async () => {
      // Ensure template snapshots are based on the same canonical project data
      // that a reload will use, rather than an unsaved browser-only draft.
      await saveScene();
      const modalEl = $("saveTemplateModal");
      if (modalEl && window.bootstrap?.Modal) new window.bootstrap.Modal(modalEl).show();
    });
    $("confirmSaveTemplateBtn")?.addEventListener("click", saveCurrentProjectAsTemplate);
    // Search input listener
    $("tplSearchInput")?.addEventListener("input", (e) => {
      activeTemplateSearch = e.target.value.toLowerCase().trim();
      renderTemplatesGallery();
    });

    // Aspect filter listener
    $("tplAspectFilter")?.addEventListener("change", (e) => {
      activeTemplateAspect = e.target.value;
      renderTemplatesGallery();
    });

    // Sort listener
    $("tplSortSelect")?.addEventListener("change", () => {
      loadTemplates();
    });

    // Category chips listener
    document.querySelectorAll(".tpl-cat-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll(".tpl-cat-chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        activeTemplateCategory = chip.dataset.cat || "all";
        renderTemplatesGallery();
      });
    });

    // Populate catalog products into personalization dropdown
    if (config.browseUrl) {
      fetch(config.browseUrl)
        .then((r) => r.json())
        .then((data) => {
          const sel = $("tplProductSelect");
          if (!sel) return;
          (data.products || []).forEach((p) => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = `${p.name} - ₹${p.price} (${p.stock} in stock)`;
            opt.dataset.name = p.name;
            opt.dataset.price = p.price;
            opt.dataset.image = p.image || "";
            sel.appendChild(opt);
          });
        })
        .catch(() => {});
    }

    // When product is picked in personalization modal, autofill fields
    $("tplProductSelect")?.addEventListener("change", (e) => {
      const prodId = e.target.value;
      if (!prodId) return;
      const opt = e.target.selectedOptions[0];
      if (opt) {
        if ($("tplProductNameInput")) $("tplProductNameInput").value = opt.dataset.name || "";
        if ($("tplSalePriceInput")) $("tplSalePriceInput").value = `₹${opt.dataset.price || ""}`;
        if ($("tplDiscountInput")) $("tplDiscountInput").value = "25% OFF";
      }
    });

    // Sync ERP variables when personalization modal is requested
    $("tplRefreshErpBtn")?.addEventListener("click", () => {
      syncErpToPersonalizeForm();
    });

    // Apply personalized template button
    $("applyPersonalizedTemplateBtn")?.addEventListener("click", () => {
      if (!pendingPersonalizeTemplate) return;
      applyPersonalizedTemplate(pendingPersonalizeTemplate);
      const modalEl = $("templatePersonalizeModal");
      if (modalEl && window.bootstrap?.Modal) {
        const m = window.bootstrap.Modal.getInstance(modalEl);
        if (m) m.hide();
      }
    });

    loadTemplates();
  }

  function loadTemplates() {
    const list = $("templatesList");
    if (!list || !config.templatesUrl) return;

    const sortVal = $("tplSortSelect")?.value || "popular";
    const url = `${config.templatesUrl}?sort=${sortVal}`;

    fetch(url)
      .then((r) => r.json())
      .then((data) => {
        allFetchedTemplates = data.templates || [];
        const countBadge = $("tplCountBadge");
        if (countBadge) countBadge.textContent = allFetchedTemplates.length;
        renderTemplatesGallery();
      })
      .catch(() => {
        list.innerHTML = `<small class="text-muted p-2 d-block text-center">Failed to load templates.</small>`;
      });
  }

  function renderTemplatesGallery() {
    const list = $("templatesList");
    if (!list) return;

    let filtered = allFetchedTemplates.filter((t) => {
      // Category filter
      if (activeTemplateCategory !== "all") {
        if (t.category_key !== activeTemplateCategory && t.category !== activeTemplateCategory) {
          return false;
        }
      }
      // Aspect filter
      if (activeTemplateAspect !== "all") {
        if (t.aspect !== activeTemplateAspect) return false;
      }
      // Search filter
      if (activeTemplateSearch) {
        const text = `${t.name} ${t.description || ""} ${t.category}`.toLowerCase();
        if (!text.includes(activeTemplateSearch)) return false;
      }
      return true;
    });

    list.innerHTML = "";
    if (filtered.length === 0) {
      list.innerHTML = `<div class="p-3 text-center text-muted small"><i class="bi bi-search me-1"></i>No matching templates found. Try searching for "Sale", "Reel", or "Wholesale".</div>`;
      return;
    }

    filtered.forEach((t) => {
      const card = document.createElement("div");
      card.className = "tpl-gallery-card mb-2";
      card.innerHTML = `
        <div class="d-flex justify-content-between align-items-center mb-1">
          <span class="tpl-card-badge text-white" style="background:${t.preview_color}; font-size:9px;">
            ${escapeHtml(t.category)}
          </span>
          <span class="badge bg-dark border border-secondary text-info" style="font-size:10px;">${escapeHtml(t.aspect || "9:16")}</span>
        </div>
        ${t.thumbnail_url ? `<img class="tpl-library-thumbnail" src="${escapeHtml(t.thumbnail_url)}" alt="${escapeHtml(t.name)} preview">` : ""}
        <div class="fw-bold text-white small mb-1">${escapeHtml(t.name)}${t.is_mine ? ' <span class="badge bg-success">My template</span>' : ""}</div>
        <div class="small text-muted mb-2 text-truncate" style="font-size:11px;">${escapeHtml(t.description || `${t.scenes?.length || 2} scenes · ${t.duration}s duration`)}</div>
        <div class="d-flex gap-2">
          <button type="button" class="btn btn-xs btn-outline-light flex-1 btn-tpl-personalize"><i class="bi bi-magic me-1 text-warning"></i>Customize</button>
          <button type="button" class="btn btn-xs btn-primary flex-1 btn-tpl-instant"><i class="bi bi-play-circle me-1"></i>Apply</button>
        </div>
        ${t.is_mine ? '<button type="button" class="btn btn-xs btn-outline-info w-100 mt-2 btn-tpl-new-project"><i class="bi bi-files me-1"></i>Use in new project</button>' : ""}
      `;

      // Quick apply button
      card.querySelector(".btn-tpl-instant")?.addEventListener("click", (e) => {
        e.stopPropagation();
        if (confirm(`Apply "${t.name}" template directly?`)) {
          applyTemplateDirectly(t);
        }
      });

      // Customize with Smart Personalization Form (Section 5)
      card.querySelector(".btn-tpl-personalize")?.addEventListener("click", (e) => {
        e.stopPropagation();
        openPersonalizeModal(t);
      });
      card.querySelector(".btn-tpl-new-project")?.addEventListener("click", (e) => {
        e.stopPropagation();
        createProjectFromTemplate(t);
      });

      // Clicking card opens personalize modal
      card.addEventListener("click", () => {
        openPersonalizeModal(t);
      });

      list.appendChild(card);
    });
  }

  async function saveCurrentProjectAsTemplate() {
    const name = $("saveTemplateName")?.value?.trim();
    if (!name || !config.templateSaveUrl) {
      toast("Enter a template name first.", false);
      return;
    }
    const button = $("confirmSaveTemplateBtn");
    if (button) button.disabled = true;
    try {
      const res = await fetch(config.templateSaveUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": config.csrfToken },
        credentials: "same-origin",
        body: JSON.stringify({
          name,
          description: $("saveTemplateDescription")?.value?.trim() || "",
          category: $("saveTemplateCategory")?.value || "reels_shorts",
          visibility: "private",
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to save template");
      const modalEl = $("saveTemplateModal");
      window.bootstrap?.Modal.getInstance(modalEl)?.hide();
      toast(`Saved reusable template: ${data.name}`);
      loadTemplates();
    } catch (error) {
      toast(error.message || "Template save failed", false);
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function createProjectFromTemplate(template) {
    if (!config.templateCreateProjectBaseUrl) return;
    const endpoint = config.templateCreateProjectBaseUrl.replace("TEMPLATE_ID", encodeURIComponent(template.id));
    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken },
        credentials: "same-origin",
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Unable to create project");
      window.location.assign(data.editor_url);
    } catch (error) {
      toast(error.message || "Template copy failed", false);
    }
  }

  function openPersonalizeModal(t) {
    pendingPersonalizeTemplate = t;
    const modalTitle = $("tplModalTitle");
    if (modalTitle) modalTitle.innerHTML = `<i class="bi bi-magic text-warning me-2"></i>Personalize "${escapeHtml(t.name)}"`;
    syncErpToPersonalizeForm();

    const modalEl = $("templatePersonalizeModal");
    if (modalEl && window.bootstrap?.Modal) {
      new window.bootstrap.Modal(modalEl).show();
    }
  }

  function syncErpToPersonalizeForm() {
    if (!config.erpContextUrl) return;
    fetch(config.erpContextUrl)
      .then((r) => r.json())
      .then((data) => {
        const v = data.variables || {};
        if ($("tplBusinessNameInput")) $("tplBusinessNameInput").value = v.business_name || "";
        if ($("tplWhatsappInput")) $("tplWhatsappInput").value = v.whatsapp || v.phone || "";
        if ($("tplProductNameInput")) $("tplProductNameInput").value = v.product_name || "";
        if ($("tplSalePriceInput")) $("tplSalePriceInput").value = v.sale_price || v.price || "";
        if ($("tplDiscountInput")) $("tplDiscountInput").value = v.discount || "20% OFF";
      })
      .catch(() => {});
  }

  function applyPersonalizedTemplate(t) {
    const customVars = {
      business_name: $("tplBusinessNameInput")?.value || "JaisTech Store",
      whatsapp: $("tplWhatsappInput")?.value || "+91 98765 43210",
      phone: $("tplWhatsappInput")?.value || "+91 98765 43210",
      product_name: $("tplProductNameInput")?.value || "Exclusive Deals",
      price: $("tplSalePriceInput")?.value || "₹499",
      sale_price: $("tplSalePriceInput")?.value || "₹399",
      discount: $("tplDiscountInput")?.value || "20% OFF",
      offer: $("tplDiscountInput")?.value || "Exclusive Limited Offer",
      stock: "In Stock",
      website: "www.jaistech.com"
    };

    project.background_color = t.background_color || "#0F172A";
    project.duration = t.duration || 6.0;
    project.metadata = project.metadata || {};
    project.metadata.scenes = t.scenes || [
      { id: "scene_1", name: "Scene 1", duration: project.duration, transition: "fade" }
    ];

    if (t.aspect === "16:9") {
      project.width = 1920;
      project.height = 1080;
    } else if (t.aspect === "1:1") {
      project.width = 1080;
      project.height = 1080;
    } else {
      project.width = 1080;
      project.height = 1920;
    }

    clips = (t.clips || []).map((c, i) => {
      let resolvedText = c.text || "";
      Object.keys(customVars).forEach((k) => {
        resolvedText = resolvedText.replaceAll(`{{${k}}}`, customVars[k]);
      });
      return {
        id: `c_${Date.now()}_${i}`,
        clip_type: c.clip_type,
        source_url: c.source_url || "",
        text: resolvedText,
        start_time: c.start_time,
        duration: c.duration,
        trim_start: 0,
        order: i,
        transition: "fade",
        style: Object.assign({ track: defaultTrackForType(c.clip_type), font_size: 48, color: "#FFFFFF", animation: "pop", x: 0.5, y: 0.5 }, c.style || {})
      };
    });

    selectedClipIndex = 0;
    selectedClipIndices = new Set([0]);
    pushState();
    fitCanvasToStage();
    refreshAll();
    scheduleSave();
    toast(`Created video with personalized template: ${t.name}!`);

    // Post usage to increment popularity
    if (config.templatesUrl) {
      fetch(config.templatesUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ template_id: t.id })
      }).catch(() => {});
    }
  }

  function applyTemplateDirectly(t) {
    project.background_color = t.background_color || "#0F172A";
    project.duration = t.duration || 6.0;
    project.metadata = project.metadata || {};
    project.metadata.scenes = t.scenes || [
      { id: "scene_1", name: "Scene 1", duration: project.duration, transition: "fade" }
    ];

    fetch(config.erpContextUrl || "")
      .then((r) => r.json())
      .then((erpData) => {
        const vars = erpData.variables || {};
        clips = (t.clips || []).map((c, i) => {
          let resolvedText = c.text || "";
          Object.keys(vars).forEach((k) => {
            resolvedText = resolvedText.replaceAll(`{{${k}}}`, vars[k]);
          });
          return {
            id: `c_${Date.now()}_${i}`,
            clip_type: c.clip_type,
            source_url: c.source_url || (c.clip_type === "image" ? vars.product_image : ""),
            text: resolvedText,
            start_time: c.start_time,
            duration: c.duration,
            trim_start: 0,
            order: i,
            transition: "fade",
            style: Object.assign({ track: defaultTrackForType(c.clip_type), font_size: 48, color: "#FFFFFF", animation: "pop", x: 0.5, y: 0.5 }, c.style || {})
          };
        });
        selectedClipIndex = 0;
        selectedClipIndices = new Set([0]);
        pushState();
        fitCanvasToStage();
        refreshAll();
        scheduleSave();
        toast(`Loaded ${t.name} with Smart ERP Data!`);
      })
      .catch(() => {
        clips = (t.clips || []).map((c, i) => ({
          id: `c_${Date.now()}_${i}`,
          clip_type: c.clip_type,
          source_url: "",
          text: c.text,
          start_time: c.start_time,
          duration: c.duration,
          trim_start: 0,
          order: i,
          transition: "fade",
          style: Object.assign({ track: defaultTrackForType(c.clip_type), font_size: 48, color: "#FFFFFF", animation: "pop", x: 0.5, y: 0.5 }, c.style || {})
        }));
        selectedClipIndex = 0;
        selectedClipIndices = new Set([0]);
        pushState();
        fitCanvasToStage();
        refreshAll();
        scheduleSave();
        toast(`Loaded ${t.name} template!`);
      });
  }

  // =========================================================
  // PHASE 3: AI VIDEO COPILOT, SCRIPT & VARIANTS
  // =========================================================

  let pendingAiPlan = null;

  function initAiCopilot() {
    const planBtn = $("aiCopilotPlanBtn");
    const promptInput = $("aiCopilotPrompt");
    const planBox = $("aiDraftPlanBox");
    const planScenesList = $("aiPlanScenesList");
    const approveBtn = $("aiApprovePlanBtn");
    const rejectBtn = $("aiRejectPlanBtn");

    if (planBtn && promptInput) {
      planBtn.addEventListener("click", () => {
        const prompt = promptInput.value.trim();
        if (!prompt) return;
        generateAiPlan(prompt);
      });
      promptInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          const prompt = promptInput.value.trim();
          if (prompt) generateAiPlan(prompt);
        }
      });
    }

    // Quick chips
    document.querySelectorAll(".ai-chip-prompt").forEach((chip) => {
      chip.addEventListener("click", () => {
        const p = chip.dataset.prompt;
        if (promptInput) promptInput.value = p;
        generateAiPlan(p);
      });
    });

    if (approveBtn) {
      approveBtn.addEventListener("click", () => {
        if (!pendingAiPlan) return;
        // User approved plan -> Modify project!
        project.background_color = pendingAiPlan.background_color || project.background_color;
        project.duration = pendingAiPlan.duration || 9.0;
        $("inspBg").value = project.background_color;

        const newClips = [];
        let runningOrder = 0;
        (pendingAiPlan.scenes || []).forEach((sc) => {
          (sc.clips || []).forEach((c) => {
            newClips.push({
              id: `c_${Date.now()}_${runningOrder}`,
              clip_type: c.clip_type || "text",
              source_url: c.source_url || "",
              text: c.text || "",
              start_time: c.start_time || 0,
              duration: c.duration || 3.0,
              trim_start: 0,
              order: runningOrder++,
              transition: "fade",
              style: Object.assign({ track: defaultTrackForType(c.clip_type || "text"), font_size: 48, color: "#FFFFFF", animation: "pop", x: 0.5, y: 0.5 }, c.style || {})
            });
          });
        });

        clips = newClips;
        selectedClipIndex = 0;
        selectedClipIndices = new Set([0]);
        if (planBox) planBox.style.display = "none";
        pendingAiPlan = null;
        pushState();
        refreshAll();
        scheduleSave();
        toast("AI Plan approved & applied to project!");
      });
    }

    if (rejectBtn) {
      rejectBtn.addEventListener("click", () => {
        pendingAiPlan = null;
        if (planBox) planBox.style.display = "none";
        toast("AI Plan cancelled.");
      });
    }

    // Script Generator
    $("generateScriptBtn")?.addEventListener("click", () => {
      if (!config.aiScriptUrl) return;
      toast("Generating full AI voiceover script...");
      fetch(config.aiScriptUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ product_name: project.title })
      })
      .then((r) => r.json())
      .then((data) => {
        const s = data.script_data;
        if (!s) return;
        $("scriptHookText").textContent = s.hook;
        $("scriptBodyText").textContent = s.script;
        $("scriptCtaText").textContent = s.cta;
        $("scriptHashtags").textContent = (s.hashtags || []).join(" ");
        $("scriptContentBox").style.display = "block";
        // Also populate into captions source text for quick sync
        const capSrc = $("captionSourceText");
        if (capSrc) capSrc.value = s.script;
        toast("Script generated successfully!");
      })
      .catch(() => toast("Script generation failed", false));
    });

    // Variants Generator
    $("loadVariantsBtn")?.addEventListener("click", () => {
      if (!config.aiVariantsUrl) return;
      toast("Generating 8 creative variants...");
      fetch(config.aiVariantsUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ product_name: project.title })
      })
      .then((r) => r.json())
      .then((data) => {
        const vList = $("variantsList");
        if (!vList) return;
        vList.innerHTML = "";
        (data.variants || []).forEach((v) => {
          const card = document.createElement("div");
          card.className = "p-2 rounded mb-1 bg-dark border border-secondary";
          card.innerHTML = `
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="small fw-bold text-white">${escapeHtml(v.name)}</span>
              <button type="button" class="btn btn-xs btn-outline-warning py-0">Apply</button>
            </div>
            <div class="small text-muted text-truncate">${escapeHtml(v.hook)}</div>
          `;
          card.querySelector("button").addEventListener("click", () => {
            project.background_color = v.bg_color;
            $("inspBg").value = project.background_color;
            if (clips[0]) {
              clips[0].text = v.hook;
              clips[0].style.color = v.color;
              clips[0].style.font_family = v.font_family;
            }
            pushState();
            refreshAll();
            scheduleSave();
            toast(`Variant "${v.name}" applied!`);
          });
          vList.appendChild(card);
        });
        toast("8 Creative Variants ready!");
      })
      .catch(() => toast("Failed to load variants", false));
    });
  }

  function generateAiPlan(prompt) {
    if (!config.aiCopilotUrl) return;
    toast("AI Copilot creating 3-scene draft plan...");
    fetch(config.aiCopilotUrl, {
      method: "POST",
      headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
      body: JSON.stringify({ prompt: prompt, product_context: { name: project.title } })
    })
    .then((r) => r.json())
    .then((data) => {
      pendingAiPlan = data.plan;
      const planBox = $("aiDraftPlanBox");
      const list = $("aiPlanScenesList");
      if (!planBox || !list || !pendingAiPlan) return;

      list.innerHTML = "";
      (pendingAiPlan.scenes || []).forEach((sc) => {
        const scEl = document.createElement("div");
        scEl.className = "p-2 rounded bg-black border border-secondary small";
        scEl.innerHTML = `
          <div class="fw-bold text-info">${escapeHtml(sc.name)}</div>
          <div class="text-white mt-1">"${escapeHtml(sc.text)}"</div>
          <div class="text-muted" style="font-size:11px;">Goal: ${escapeHtml(sc.goal)}</div>
        `;
        list.appendChild(scEl);
      });

      planBox.style.display = "block";
      planBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
      toast("Draft plan ready! Review and Approve.");
    })
    .catch(() => toast("AI Copilot request failed", false));
  }

  // =========================================================
  // PHASE 3: REAL CAPTIONS (SRT / VTT / TIMESTAMPS)
  // =========================================================

  function initCaptions() {
    const genBtn = $("generateCaptionsBtn");
    const styleSel = $("captionStyleSelect");
    const srcText = $("captionSourceText");
    const list = $("captionsTimelineList");

    let lastSrt = "";
    let lastVtt = "";

    if (genBtn) {
      genBtn.addEventListener("click", () => {
        if (!config.captionsUrl) return;
        toast("Generating speech timestamps...");
        fetch(config.captionsUrl, {
          method: "POST",
          headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
          body: JSON.stringify({
            text: srcText ? srcText.value : "",
            style: styleSel ? styleSel.value : "karaoke"
          })
        })
        .then((r) => r.json())
        .then((data) => {
          lastSrt = data.srt || "";
          lastVtt = data.vtt || "";
          if (list) {
            list.innerHTML = "";
            (data.captions || []).forEach((cap) => {
              const row = document.createElement("div");
              row.className = "p-1 px-2 rounded bg-dark border border-secondary d-flex justify-content-between align-items-center";
              row.innerHTML = `
                <span class="small font-mono text-warning">${cap.start}s - ${cap.end}s</span>
                <span class="small text-white text-truncate flex-1 ms-2">${escapeHtml(cap.text)}</span>
                <button type="button" class="btn btn-xs btn-outline-info py-0">Add</button>
              `;
              row.querySelector("button").addEventListener("click", () => {
                addClip("text", cap.text, {
                  track: "track_caption_1",
                  font_size: 40,
                  color: "#FACC15",
                  bg_color: "rgba(0,0,0,0.75)",
                  position: "bottom",
                  x: 0.5,
                  y: 0.82
                });
                toast("Caption added to track!");
              });
              list.appendChild(row);
            });
          }
          toast(`Generated ${data.count} timed caption blocks!`);
        })
        .catch(() => toast("Failed to generate captions", false));
      });
    }

    $("exportSrtBtn")?.addEventListener("click", () => {
      if (!lastSrt) {
        toast("Please generate captions first", false);
        return;
      }
      downloadFile(lastSrt, "subtitles.srt", "text/plain");
      toast("Exported subtitles.srt");
    });

    $("exportVttBtn")?.addEventListener("click", () => {
      if (!lastVtt) {
        toast("Please generate captions first", false);
        return;
      }
      downloadFile(lastVtt, "subtitles.vtt", "text/vtt");
      toast("Exported subtitles.vtt");
    });
  }

  function downloadFile(content, fileName, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = fileName;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  // =========================================================
  // PHASE 3: SMART RESIZE
  // =========================================================

  function initSmartResize() {
    document.querySelectorAll(".smart-resize-opt").forEach((opt) => {
      opt.addEventListener("click", (e) => {
        e.preventDefault();
        const preset = opt.dataset.preset;
        if (!config.smartResizeUrl) return;
        toast(`Smart Resizing for ${opt.textContent.trim()}...`);
        fetch(config.smartResizeUrl, {
          method: "POST",
          headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
          body: JSON.stringify({ preset: preset })
        })
        .then((r) => r.json())
        .then((data) => {
          project.width = data.width;
          project.height = data.height;
          canvas.width = data.width;
          canvas.height = data.height;
          $("currentPresetName").textContent = data.name;
          $("projectPresetLabel").textContent = `${data.name} · ${data.width}×${data.height}`;

          // Update clips with safe area recalibration
          if (Array.isArray(data.adjusted_clips)) {
            data.adjusted_clips.forEach((adj) => {
              const matched = clips.find((c) => c.id === adj.id || c.text === adj.text);
              if (matched && adj.style) {
                matched.style.y = adj.style.y;
                matched.style.font_size = adj.style.font_size;
              }
            });
          }

          pushState();
          refreshAll();
          scheduleSave();
          toast(`Project intelligently resized to ${data.name}!`);
        })
        .catch(() => toast("Smart resize failed", false));
      });
    });
  }

  // =========================================================
  // PHASE 3: AI VISUAL TOOLS
  // =========================================================

  function initAiVisualTools() {
    const statusBox = $("aiVisualStatus");
    const runTool = (action, prompt = "") => {
      if (!config.aiVisualToolsUrl) return;
      if (statusBox) {
        statusBox.style.display = "block";
        statusBox.innerHTML = `<span class="spinner-border spinner-border-sm me-2 text-warning"></span>AI processing: ${action}...`;
      }
      fetch(config.aiVisualToolsUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ action: action, prompt: prompt })
      })
      .then((r) => r.json())
      .then((data) => {
        if (statusBox) {
          statusBox.innerHTML = `<i class="bi bi-check-circle-fill text-success me-1"></i> ${escapeHtml(data.message)}`;
        }
        toast(data.message);
      })
      .catch(() => {
        if (statusBox) statusBox.style.display = "none";
        toast("AI Visual action failed", false);
      });
    };

    $("aiRemoveBgBtn")?.addEventListener("click", () => runTool("remove_bg"));
    $("aiEnhanceImgBtn")?.addEventListener("click", () => runTool("enhance"));
    $("aiGenBgBtn")?.addEventListener("click", () => runTool("generate_bg", "Luxurious marble podium with studio lighting"));
    $("aiSmartCropBtn")?.addEventListener("click", () => runTool("smart_crop"));
  }

  // =========================================================
  // PHASE 3: QUICK CREATE MODE (Under 2 Minutes)
  // =========================================================

  function initQuickCreate() {
    // Populate products in quick create dropdown
    if (config.browseUrl) {
      fetch(config.browseUrl)
        .then((r) => r.json())
        .then((data) => {
          const sel = $("qcProductSelect");
          if (!sel) return;
          (data.products || []).forEach((p) => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = `${p.name} - ₹${p.price} (${p.stock} in stock)`;
            sel.appendChild(opt);
          });
        })
        .catch(() => {});
    }

    $("qcGenerateDraftBtn")?.addEventListener("click", () => {
      const prodId = $("qcProductSelect")?.value;
      const goal = $("qcGoalSelect")?.value || "flash_sale";
      const platform = $("qcPlatformSelect")?.value || "instagram_reel";
      const style = $("qcStyleSelect")?.value || "energetic";

      if (!config.quickCreateUrl) return;
      toast("Generating instant Reel draft in Quick Create mode...");
      fetch(config.quickCreateUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ product_id: prodId, goal: goal, platform: platform, style: style })
      })
      .then((r) => r.json())
      .then((data) => {
        // Close modal
        const modalEl = $("quickCreateModal");
        if (modalEl && window.bootstrap?.Modal) {
          const m = window.bootstrap.Modal.getInstance(modalEl);
          if (m) m.hide();
        }
        // Update current project state
        const pData = data.project_data;
        if (pData) {
          project.title = pData.title;
          project.duration = pData.duration;
          project.width = pData.width;
          project.height = pData.height;
          $("projectTitleInput").value = pData.title;
          clips = (pData.clips || []).map((c, i) => ({
            id: c.id,
            clip_type: c.clip_type,
            source_url: c.source_url || "",
            text: c.text || "",
            start_time: c.start_time,
            duration: c.duration,
            trim_start: c.trim_start || 0,
            order: i,
            transition: c.transition || "fade",
            style: Object.assign({ track: defaultTrackForType(c.clip_type), font_size: 48, color: "#FFFFFF", animation: "pop", x: 0.5, y: 0.5 }, c.style || {})
          }));
        }
        selectedClipIndex = 0;
        selectedClipIndices = new Set([0]);
        pushState();
        refreshAll();
        scheduleSave();
        toast("Quick Create Reel completed in under 2 minutes!");
      })
      .catch(() => toast("Quick Create failed", false));
    });

    // One-click Apply Brand globally
    $("applyBrandKitGlobalBtn")?.addEventListener("click", () => {
      fetch(config.erpContextUrl || "")
        .then((r) => r.json())
        .then((data) => {
          const v = data.variables || {};
          clips.forEach((c) => {
            if (c.clip_type === "text" && c.text) {
              Object.keys(v).forEach((k) => {
                c.text = c.text.replaceAll(`{{${k}}}`, v[k]);
              });
            }
          });
          pushState();
          refreshAll();
          scheduleSave();
          toast("Brand kit & ERP variables applied across all layers!");
        })
        .catch(() => toast("Could not apply brand variables", false));
    });
  }

  function initProductSearch() {
    const input = $("productSearch");
    if (input) input.addEventListener("input", () => loadProducts(input.value));
    $("addSelectedProductFields")?.addEventListener("click", async () => {
      const selected = window.__studioSelectedProduct;
      if (!selected || !config.productInsertFieldsUrl) return toast("Select a product first.", false);
      const fields = [...document.querySelectorAll("#productFieldPanel input:checked")].map((item) => item.value);
      if (!fields.length) return toast("Select at least one product field.", false);
      await saveScene();
      fetch(config.productInsertFieldsUrl, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": config.csrfToken },
        body: JSON.stringify({ product_id: selected.id, fields }),
      })
        .then((response) => response.ok ? response.json() : response.json().then((data) => Promise.reject(data)))
        .then(() => { toast("Product fields added. Reloading the saved project..."); window.location.reload(); })
        .catch((error) => toast(error.error || "Unable to add selected product fields.", false));
    });
  }

  function loadProducts(query) {
    if (!config.browseUrl) return;
    const url = query ? config.browseUrl + "?q=" + encodeURIComponent(query) : config.browseUrl;
    fetch(url)
      .then((r) => r.json())
      .then((data) => {
        const list = $("productList");
        if (!list) return;
        list.innerHTML = "";
        (data.products || []).forEach((p) => {
          const card = document.createElement("div");
          card.className = "product-card";
          card.innerHTML = `
            <div class="product-title">${escapeHtml(p.name)}</div>
            <div class="d-flex justify-content-between align-items-center mt-1">
              <span class="product-price-tag">₹${p.price}</span>
              <span class="small text-muted">${p.stock} in stock</span>
            </div>
            <button class="btn btn-xs btn-outline-primary w-100 mt-2"><i class="bi bi-plus me-1"></i>Add to Reel</button>
          `;
          card.querySelector("button").addEventListener("click", () => {
            window.__studioSelectedProduct = p;
            const panel = $("productFieldPanel");
            if (panel) panel.style.display = "block";
            const title = $("productFieldTitle");
            if (title) title.textContent = `Selected: ${p.name}`;
            toast(`Choose fields for ${p.name}`);
          });
          if (p.image_url) {
            const image = document.createElement("img");
            image.className = "product-card-image";
            image.src = p.image_url;
            image.alt = p.name || "Product image";
            image.loading = "lazy";
            card.prepend(image);
            const addImage = document.createElement("button");
            addImage.type = "button";
            addImage.className = "btn btn-xs btn-outline-info w-100 mt-1";
            addImage.textContent = "Add image";
            addImage.addEventListener("click", () => addClip("image", p.name, { source_url: p.image_url, product_id: p.id, duration: 3 }));
            card.appendChild(addImage);
          }
          if (p.description) {
            const addDetails = document.createElement("button");
            addDetails.type = "button";
            addDetails.className = "btn btn-xs btn-outline-secondary w-100 mt-1";
            addDetails.textContent = "Add description";
            addDetails.addEventListener("click", () => addClip("text", p.description, { font_size: 32, color: "#FFFFFF", product_id: p.id }));
            card.appendChild(addDetails);
          }
          list.appendChild(card);
        });
      })
      .catch(() => {});
  }

  function initAiAssistant() {
    initAiCopilot();
  }

  // =========================================================
  // CRM, ADS & AUDIO TAB INTEGRATIONS (PHASE 3)
  // =========================================================

  function initCrmTab() {
    let crmSource = "lead";
    function loadCrmRecords(query = "") {
      const list = $("crmRecordResults");
      if (!list || !config.crmRecordsUrl) return;
      const url = `${config.crmRecordsUrl}?source=${encodeURIComponent(crmSource)}&q=${encodeURIComponent(query)}`;
      fetch(url, { credentials: "same-origin" })
        .then((response) => response.ok ? response.json() : Promise.reject())
        .then((data) => {
          list.replaceChildren();
          const records = data.records || [];
          if (!records.length) {
            list.textContent = "No authorized records found.";
            return;
          }
          records.forEach((record) => {
            const row = document.createElement("div");
            row.className = "p-2 rounded bg-dark border border-secondary mb-1";
            const label = [record.name, record.company, record.phone || record.email].filter(Boolean).join(" · ");
            row.innerHTML = `<div class="small fw-bold text-white text-truncate">${escapeHtml(label)}</div><button type="button" class="btn btn-xs btn-outline-info mt-1">Link & add name</button>`;
            row.querySelector("button").addEventListener("click", () => linkCrmRecord(record));
            list.appendChild(row);
          });
        })
        .catch(() => { list.textContent = "Unable to load CRM records."; });
    }

    function linkCrmRecord(record) {
      fetch(config.crmRecordsUrl, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": config.csrfToken },
        body: JSON.stringify({ source: record.source, record_id: record.id }),
      })
        .then((response) => response.ok ? response.json() : Promise.reject())
        .then((data) => {
          const value = data.record;
          addClip("text", value.name, { font_size: 40, color: "#38BDF8", crm_source: value.source, crm_record_id: value.id });
          if (value.phone) addClip("text", value.phone, { font_size: 30, color: "#FFFFFF", crm_source: value.source, crm_record_id: value.id });
          loadContacts();
          toast(`${value.name} linked to this project.`);
        })
        .catch(() => toast("This CRM record is unavailable.", false));
    }

    document.querySelectorAll("[data-crm-source]").forEach((button) => button.addEventListener("click", () => {
      crmSource = button.dataset.crmSource;
      document.querySelectorAll("[data-crm-source]").forEach((item) => item.classList.toggle("active", item === button));
      loadCrmRecords($("crmRecordSearch")?.value || "");
    }));
    $("crmRecordSearch")?.addEventListener("input", (event) => loadCrmRecords(event.target.value));
    function loadContacts() {
      if (!config.contactListUrl) return;
      fetch(config.contactListUrl)
        .then((r) => r.json())
        .then((data) => {
          const list = $("contactList");
          if (!list) return;
          list.innerHTML = "";
          const filter = $("contactTypeFilter")?.value || "all";
          const contacts = (data.contacts || []).filter(c => filter === "all" || c.contact_type === filter);
          if (!contacts.length) {
            list.innerHTML = `<small class="text-muted p-2 d-block text-center">No contacts found.</small>`;
            return;
          }
          contacts.forEach((c) => {
            const div = document.createElement("div");
            div.className = "p-2 rounded bg-dark border border-secondary mb-1 d-flex justify-content-between align-items-center";
            div.innerHTML = `
              <div style="min-width:0;" class="flex-grow-1 me-2">
                <div class="small fw-bold text-white text-truncate">${escapeHtml(c.display_name || "Contact")}</div>
                <div class="small text-muted">${escapeHtml(c.contact_type)} · ${escapeHtml(c.phone || c.email || "No contact info")}</div>
              </div>
              <div class="d-flex gap-1 align-items-center">
                <button type="button" class="btn btn-xs btn-outline-info" title="Add contact info to canvas"><i class="bi bi-plus"></i></button>
                <button type="button" class="btn btn-xs btn-outline-danger" title="Remove contact"><i class="bi bi-trash3"></i></button>
              </div>
            `;
            div.querySelector(".btn-outline-info").addEventListener("click", () => {
              addClip("text", `${c.display_name} (${c.phone || ""})`, { font_size: 40, color: "#38BDF8" });
              toast(`Added ${c.display_name} to canvas`);
            });
            div.querySelector(".btn-outline-danger").addEventListener("click", () => {
              if (!config.contactDeleteUrl) return;
              const delUrl = config.contactDeleteUrl.replace(/\/delete\/$/, `/${c.id}/delete/`);
              fetch(delUrl, { method: "POST", headers: { "X-CSRFToken": config.csrfToken } })
                .then(() => {
                  loadContacts();
                  toast("Contact removed");
                })
                .catch(() => toast("Failed to remove contact", false));
            });
            list.appendChild(div);
          });
        })
        .catch(() => {});
    }

    $("contactTypeFilter")?.addEventListener("change", loadContacts);

    $("addContactBtn")?.addEventListener("click", () => {
      const name = $("contactNameInput")?.value?.trim();
      const phone = $("contactPhoneInput")?.value?.trim();
      const type = $("contactTypeInput")?.value || "customer";
      if (!name) {
        toast("Please enter contact name", false);
        return;
      }
      fetch(config.contactListUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({
          contact_type: type,
          display_name: name,
          phone: phone || "",
          object_type: "auth.user",
          object_id: config.projectId
        })
      })
      .then((r) => r.json())
      .then((data) => {
        if (data.id) {
          loadContacts();
          toast("Contact added!");
          if ($("contactNameInput")) $("contactNameInput").value = "";
          if ($("contactPhoneInput")) $("contactPhoneInput").value = "";
        } else {
          toast(data.error || "Failed to add contact", false);
        }
      })
      .catch(() => toast("Failed to add contact", false));
    });

    window._loadContacts = loadContacts;
    window._loadCrmRecords = loadCrmRecords;
  }

  function initAdsTab() {
    function loadCampaigns() {
      if (!config.campaignListUrl) return;
      fetch(config.campaignListUrl)
        .then((r) => r.json())
        .then((data) => {
          const list = $("campaignList");
          if (!list) return;
          list.innerHTML = "";
          const campaigns = data.campaigns || [];
          if (!campaigns.length) {
            list.innerHTML = `<small class="text-muted p-2 d-block text-center">No campaigns linked yet.</small>`;
            return;
          }
          campaigns.forEach((c) => {
            const div = document.createElement("div");
            div.className = "p-2 rounded bg-dark border border-secondary mb-1 d-flex justify-content-between align-items-center";
            div.innerHTML = `
              <div style="min-width:0;" class="flex-grow-1 me-2">
                <div class="small fw-bold text-white text-truncate">${escapeHtml(c.campaign_name || "Campaign")}</div>
                <div class="small text-muted">${escapeHtml(c.platform)} · <span class="badge bg-secondary" style="font-size:10px;">${escapeHtml(c.status)}</span></div>
              </div>
              <div class="d-flex gap-1 align-items-center">
                <button type="button" class="btn btn-xs btn-outline-info" title="Add CTA badge to canvas"><i class="bi bi-plus"></i></button>
                <button type="button" class="btn btn-xs btn-outline-danger" title="Remove campaign"><i class="bi bi-trash3"></i></button>
              </div>
            `;
            div.querySelector(".btn-outline-info").addEventListener("click", () => {
              addClip("text", `Promo: ${c.campaign_name}`, { font_size: 44, color: "#F59E0B" });
              toast(`Added campaign badge to canvas`);
            });
            div.querySelector(".btn-outline-danger").addEventListener("click", () => {
              if (!config.campaignDeleteUrl) return;
              const delUrl = config.campaignDeleteUrl.replace(/\/delete\/$/, `/${c.id}/delete/`);
              fetch(delUrl, { method: "POST", headers: { "X-CSRFToken": config.csrfToken } })
                .then(() => {
                  loadCampaigns();
                  toast("Campaign removed");
                })
                .catch(() => toast("Failed to remove campaign", false));
            });
            list.appendChild(div);
          });
        })
        .catch(() => {});
    }

    $("addCampaignBtn")?.addEventListener("click", () => {
      const name = $("campaignNameInput")?.value?.trim();
      const platform = $("campaignPlatformInput")?.value || "instagram";
      if (!name) {
        toast("Please enter campaign name", false);
        return;
      }
      fetch(config.campaignListUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({
          campaign_name: name,
          platform: platform,
          status: "active",
          object_type: "auth.user",
          object_id: config.projectId
        })
      })
      .then((r) => r.json())
      .then((data) => {
        if (data.id) {
          loadCampaigns();
          toast("Campaign linked!");
          if ($("campaignNameInput")) $("campaignNameInput").value = "";
        } else {
          toast(data.error || "Failed to link campaign", false);
        }
      })
      .catch(() => toast("Failed to link campaign", false));
    });

    window._loadCampaigns = loadCampaigns;
  }

  function initAudioTab() {
    const audioDropZone = $("audioDropZone");
    const audioFileInput = $("audioFileInput");

    function uploadAudio(file) {
      if (!file || !config.audioUploadUrl) return;
      const formData = new FormData();
      formData.append("file", file);
      formData.append("name", $("audioName")?.value?.trim() || file.name.replace(/\.[^/.]+$/, ""));
      formData.append("audio_type", $("audioType")?.value || "music");

      toast(`Uploading audio ${file.name}...`);
      fetch(config.audioUploadUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken },
        body: formData
      })
      .then((r) => r.json())
      .then((data) => {
        if (data.id) {
          toast(`Uploaded ${data.name}!`);
          loadAudioList();
          const targetTrack = data.audio_type === "voiceover" ? "track_voice_1" : (data.audio_type === "sound_effect" ? "track_sfx_1" : "track_music_1");
          addClip("audio", data.name, { track: targetTrack, source_url: data.url, duration: Math.min(project.duration, data.duration || 6) });
          if ($("audioName")) $("audioName").value = "";
        } else {
          toast(data.error || "Upload failed", false);
        }
      })
      .catch(() => toast("Audio upload failed", false));
    }

    if (audioDropZone && audioFileInput) {
      audioDropZone.addEventListener("click", () => audioFileInput.click());
      audioDropZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        audioDropZone.classList.add("hover");
      });
      audioDropZone.addEventListener("dragleave", () => audioDropZone.classList.remove("hover"));
      audioDropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        audioDropZone.classList.remove("hover");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
          uploadAudio(e.dataTransfer.files[0]);
        }
      });
      audioFileInput.addEventListener("change", (e) => {
        if (e.target.files && e.target.files[0]) {
          uploadAudio(e.target.files[0]);
        }
      });
    }

    function loadAudioList() {
      if (!config.audioListUrl) return;
      fetch(config.audioListUrl)
        .then((r) => r.json())
        .then((data) => {
          const list = $("audioList");
          if (!list) return;
          list.innerHTML = "";
          const audios = data.audios || [];
          if (!audios.length) {
            list.innerHTML = `<small class="text-muted p-2 d-block text-center">No audio uploaded yet.</small>`;
            return;
          }
          audios.forEach((a) => {
            const div = document.createElement("div");
            div.className = "audio-stock-item mb-1";
            div.innerHTML = `
              <div class="audio-stock-icon"><i class="bi bi-music-note-beamed text-warning"></i></div>
              <div class="audio-stock-info flex-grow-1 me-2" style="min-width:0;">
                <span class="audio-stock-title text-truncate d-block">${escapeHtml(a.name)}</span>
                <span class="audio-stock-meta">${escapeHtml(a.audio_type || "audio")} · ${a.duration ? Math.round(a.duration) + "s" : ""}</span>
              </div>
              <div class="d-flex gap-1 align-items-center">
                <button type="button" class="btn btn-xs btn-outline-info" title="Play preview"><i class="bi bi-play-fill"></i></button>
                <button type="button" class="btn btn-xs btn-outline-success" title="Add to timeline"><i class="bi bi-plus"></i></button>
                <button type="button" class="btn btn-xs btn-outline-danger" title="Delete audio"><i class="bi bi-trash3"></i></button>
              </div>
            `;
            const preview = document.createElement("audio");
            preview.preload = "metadata";
            preview.src = a.url || "";
            preview.addEventListener("loadedmetadata", () => {
              if (!a.duration && Number.isFinite(preview.duration)) {
                const meta = div.querySelector(".audio-stock-meta");
                if (meta) meta.textContent = `${a.audio_type || "audio"} · ${Math.round(preview.duration)}s`;
              }
            });
            preview.addEventListener("error", () => toast(`Audio preview unavailable: ${a.name}`, false));
            const previewButton = div.querySelector(".btn-outline-info");
            previewButton.addEventListener("click", () => {
              if (!a.url) return toast("Audio file is unavailable.", false);
              if (preview.paused) {
                preview.play().then(() => { previewButton.innerHTML = '<i class="bi bi-pause-fill"></i>'; })
                  .catch(() => toast(`Browser cannot play ${a.name}.`, false));
              } else {
                preview.pause();
                previewButton.innerHTML = '<i class="bi bi-play-fill"></i>';
              }
            });
            preview.addEventListener("ended", () => { previewButton.innerHTML = '<i class="bi bi-play-fill"></i>'; });
            div.querySelector(".btn-outline-success").addEventListener("click", () => {
              const targetTrack = a.audio_type === "voiceover" ? "track_voice_1" : (a.audio_type === "sound_effect" ? "track_sfx_1" : "track_music_1");
              if (!a.url) return toast("Audio file is unavailable.", false);
              addClip("audio", a.name, { track: targetTrack, source_url: a.url, duration: Math.min(project.duration, a.duration || 6) });
              toast(`Added ${a.name} to timeline`);
            });
            div.querySelector(".btn-outline-danger").addEventListener("click", () => {
              if (!config.audioDeleteUrl) return;
              const delUrl = config.audioDeleteUrl.replace(/\/delete\/$/, `/${a.id}/delete/`);
              fetch(delUrl, { method: "POST", headers: { "X-CSRFToken": config.csrfToken } })
                .then(() => {
                  loadAudioList();
                  toast("Audio deleted");
                })
                .catch(() => toast("Failed to delete audio", false));
            });
            list.appendChild(div);
          });
        })
        .catch(() => {});
    }

    // Stock Audio Presets
    $("applyStockAudio1")?.addEventListener("click", () => {
      addClip("audio", "Energetic Promo Beats", { track: "track_music_1", duration: Math.min(project.duration, 15) });
      toast("Added Energetic Promo Beats to music track!");
    });

    $("applyStockAudio2")?.addEventListener("click", () => {
      addClip("audio", "Festive Indian Dhol", { track: "track_music_1", duration: Math.min(project.duration, 20) });
      toast("Added Festive Indian Dhol to music track!");
    });

    window._loadAudioList = loadAudioList;
  }

  // =========================================================
  // VERSION HISTORY TAB (PHASE 4)
  // =========================================================

  function initVersionsTab() {
    function loadVersions() {
      if (!config.versionsUrl) return;
      fetch(config.versionsUrl)
        .then(r => r.json())
        .then(data => {
          const list = $("versionsList");
          if (!list) return;
          list.innerHTML = "";
          const versions = data.versions || [];
          if (!versions.length) {
            list.innerHTML = `<small class="text-muted p-2 d-block text-center">No snapshots saved yet.</small>`;
            return;
          }
          versions.forEach(v => {
            const card = document.createElement("div");
            card.className = "p-2 rounded bg-dark border border-secondary d-flex justify-content-between align-items-center";
            const dateStr = new Date(v.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
            card.innerHTML = `
              <div style="min-width:0;" class="flex-grow-1 me-2">
                <div class="small fw-bold text-white text-truncate">${escapeHtml(v.version_label)}</div>
                <div class="small text-muted">v${v.version_number} · ${dateStr}</div>
              </div>
              <button type="button" class="btn btn-xs btn-outline-info text-nowrap" title="Restore this version">
                <i class="bi bi-arrow-counterclockwise me-1"></i>Restore
              </button>
            `;
            card.querySelector("button").addEventListener("click", () => {
              if (confirm(`Restore ${v.version_label} (v${v.version_number})? Current state will be auto-backed up.`)) {
                toast(`Restoring v${v.version_number}...`);
                fetch(`${config.versionsUrl}${v.id}/restore/`, {
                  method: "POST",
                  headers: { "X-CSRFToken": config.csrfToken }
                })
                .then(r => r.json())
                .then(res => {
                  if (res.status === "restored") {
                    toast(`Version ${v.version_number} restored! Reloading...`);
                    setTimeout(() => window.location.reload(), 600);
                  }
                })
                .catch(() => toast("Failed to restore version", false));
              }
            });
            list.appendChild(card);
          });
        })
        .catch(() => {});
    }

    $("createVersionBtn")?.addEventListener("click", () => {
      const label = $("versionLabelInput")?.value?.trim() || prompt("Enter version label:", "Checkpoint Snapshot");
      if (!label) return;
      toast("Creating version snapshot...");
      fetch(config.versionsUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ version_label: label })
      })
      .then(r => r.json())
      .then(data => {
        if (data.id) {
          toast(`Saved v${data.version_number}: ${data.version_label}`);
          if ($("versionLabelInput")) $("versionLabelInput").value = "";
          loadVersions();
        }
      })
      .catch(() => toast("Failed to create version", false));
    });

    window._loadVersions = loadVersions;
  }

  // =========================================================
  // VIDEO THUMBNAIL TAB (PHASE 4)
  // =========================================================

  function initThumbnailTab() {
    $("generateThumbBtn")?.addEventListener("click", () => {
      const headline = $("thumbHeadlineInput")?.value?.trim() || project.title;
      const cta = $("thumbCtaSelect")?.value || "WATCH NOW";
      toast("Generating cover thumbnail...");

      fetch(config.thumbnailGenerateUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ time_offset: currentTime, headline: headline, cta: cta })
      })
      .then(r => r.json())
      .then(data => {
        if (data.thumbnail_url) {
          const img = $("thumbPreviewImg");
          const placeholder = $("thumbEmptyPlaceholder");
          if (img) {
            img.src = data.thumbnail_url;
            img.style.display = "block";
          }
          if (placeholder) placeholder.style.display = "none";
          toast("Thumbnail generated & attached!");
        }
      })
      .catch(() => toast("Thumbnail generation error", false));
    });
  }

  // =========================================================
  // SOCIAL PUBLISHING TAB (PHASE 4)
  // =========================================================

  function initSocialPublishTab() {
    function checkSocialConfig() {
      if (!config.socialPublishUrl) return;
      fetch(config.socialPublishUrl)
        .then(r => r.json())
        .then(data => {
          const platform = $("pubPlatformSelect")?.value || "instagram";
          const info = data.integrations?.[platform];
          const notice = $("pubConfigNotice");
          if (!notice) return;
          if (info && info.configured) {
            notice.className = "alert alert-success small p-2 mb-3";
            notice.innerHTML = `<i class="bi bi-check-circle-fill me-1"></i><strong>${escapeHtml(platform.toUpperCase())} Connected:</strong> ${escapeHtml(info.account)}`;
            notice.style.display = "block";
          } else if (info) {
            notice.className = "alert alert-warning small p-2 mb-3";
            notice.innerHTML = `<i class="bi bi-exclamation-triangle-fill me-1"></i><strong>Configuration Required:</strong> ${escapeHtml(info.instruction)}`;
            notice.style.display = "block";
          }
        })
        .catch(() => {});
    }

    $("pubPlatformSelect")?.addEventListener("change", checkSocialConfig);

    $("publishSocialBtn")?.addEventListener("click", () => {
      const platform = $("pubPlatformSelect")?.value || "instagram";
      const caption = $("pubCaptionText")?.value?.trim() || "";
      const hashtags = $("pubHashtagsInput")?.value?.trim() || "";
      const scheduleTime = $("pubScheduleInput")?.value || "";

      toast(`Checking & publishing to ${platform}...`);
      fetch(config.socialPublishUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ platform: platform, caption: caption, hashtags: hashtags, schedule_time: scheduleTime })
      })
      .then(r => r.json())
      .then(data => {
        if (data.status === "configuration_required") {
          toast(data.error, false);
          const notice = $("pubConfigNotice");
          if (notice) {
            notice.className = "alert alert-danger small p-2 mb-3";
            notice.innerHTML = `<strong>${escapeHtml(data.error)}</strong><div class="mt-1">${escapeHtml(data.instruction)}</div>`;
            notice.style.display = "block";
          }
        } else {
          toast(data.message || `Successfully sent to ${platform}!`, true);
        }
      })
      .catch(() => toast("Publish request failed", false));
    });

    window._loadSocialPublish = checkSocialConfig;
  }

  // =========================================================
  // CAMPAIGN AUTOMATION TAB (PHASE 4)
  // =========================================================

  function initAutomationTab() {
    function loadAutomationProducts() {
      if (!config.browseUrl) return;
      fetch(config.browseUrl)
        .then(r => r.json())
        .then(data => {
          const sel = $("autoProductSelect");
          if (!sel) return;
          sel.innerHTML = `<option value="">-- Choose Product from Catalog --</option>`;
          (data.products || []).forEach(p => {
            const opt = document.createElement("option");
            opt.value = p.id;
            opt.textContent = `${p.name} (₹${p.price})`;
            sel.appendChild(opt);
          });
        })
        .catch(() => {});
    }

    $("generateAutomationBundleBtn")?.addEventListener("click", () => {
      const prodId = $("autoProductSelect")?.value;
      const resArea = $("automationResultsArea");
      if (resArea) resArea.innerHTML = `<div class="p-3 text-center text-muted"><div class="spinner-border spinner-border-sm text-warning me-2"></div>Generating 1-Video, 3-Variants & 5-Posts...</div>`;

      toast("Generating omnichannel campaign bundle...");
      fetch(config.campaignAutomationUrl, {
        method: "POST",
        headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
        body: JSON.stringify({ product_id: prodId })
      })
      .then(r => r.json())
      .then(data => {
        if (!resArea) return;
        resArea.innerHTML = "";

        // 1. Variants
        const varHeading = document.createElement("div");
        varHeading.className = "small fw-bold text-warning mb-1";
        varHeading.innerHTML = `<i class="bi bi-collection-play me-1"></i>3 Creative Video Variants`;
        resArea.appendChild(varHeading);

        (data.variants || []).forEach(v => {
          const div = document.createElement("div");
          div.className = "p-2 rounded bg-dark border border-secondary mb-1";
          div.innerHTML = `
            <div class="small fw-bold text-white">${escapeHtml(v.style)}</div>
            <div class="small text-warning">${escapeHtml(v.headline)}</div>
            <div class="small text-muted">${escapeHtml(v.cta)}</div>
            <button type="button" class="btn btn-xs btn-outline-warning mt-1"><i class="bi bi-plus me-1"></i>Apply Variant Headline</button>
          `;
          div.querySelector("button").addEventListener("click", () => {
            addClip("text", v.headline, { font_size: 44, color: "#FBBF24" });
            toast(`Applied variant: ${v.style}`);
          });
          resArea.appendChild(div);
        });

        // 2. Multi-Platform Social Posts
        const postHeading = document.createElement("div");
        postHeading.className = "small fw-bold text-info mt-3 mb-1";
        postHeading.innerHTML = `<i class="bi bi-share me-1"></i>5 Platform-Specific Social Posts`;
        resArea.appendChild(postHeading);

        (data.social_posts || []).forEach(sp => {
          const div = document.createElement("div");
          div.className = "p-2 rounded bg-dark border border-secondary mb-1";
          div.innerHTML = `
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="small fw-bold text-white">${escapeHtml(sp.platform)}</span>
              <span class="badge bg-secondary" style="font-size:10px;">${escapeHtml(sp.format)}</span>
            </div>
            <div class="small text-muted mb-1">${escapeHtml(sp.caption)}</div>
            <div class="small text-info text-truncate">${escapeHtml(sp.hashtags)}</div>
            <button type="button" class="btn btn-xs btn-outline-info mt-1"><i class="bi bi-clipboard me-1"></i>Copy Caption</button>
          `;
          div.querySelector("button").addEventListener("click", () => {
            navigator.clipboard.writeText(`${sp.caption}\n\n${sp.hashtags}`);
            toast(`Copied ${sp.platform} caption!`);
          });
          resArea.appendChild(div);
        });

        toast("Omnichannel Campaign Bundle Ready!");
      })
      .catch(() => toast("Failed to generate campaign bundle", false));
    });

    window._loadAutomationProducts = loadAutomationProducts;
  }

  // =========================================================
  // PHASE 12: AI PROMPT-TO-VIDEO WIZARD & SCENE REGENERATION
  // =========================================================

  let wizardPlan = null;

  function initAiVideoWizard() {
    const promptInput = $("aiWizPrompt");
    const generateBtn = $("aiWizGenerateBtn");
    const regenAllBtn = $("aiWizRegenBtn");
    const applyBtn = $("aiWizApplyBtn");
    const productSelect = $("aiWizProduct");
    const discountInput = $("aiWizDiscount");
    const langSelect = $("aiWizLanguage");
    const durSelect = $("aiWizDuration");
    const ratioSelect = $("aiWizAspectRatio");
    const styleSelect = $("aiWizStyle");
    const scenesContainer = $("aiWizScenesContainer");
    const metaSpan = $("aiWizPlanMeta");
    const clarifyBox = $("aiWizClarificationBox");
    const summaryBox = $("aiWizResolvedSummary");

    // Populate products dropdown from ERP context
    if (config.erpContextUrl && productSelect) {
      fetch(config.erpContextUrl)
        .then((r) => r.json())
        .then((data) => {
          if (data.variables && data.variables.product_name) {
            const opt = document.createElement("option");
            opt.value = data.selected_product ? data.selected_product.id : "";
            opt.textContent = `${data.variables.product_name} (${data.variables.price || ""})`;
            productSelect.appendChild(opt);
          }
        })
        .catch(() => {});
    }

    // Quick prompt chips
    document.querySelectorAll(".wiz-prompt-sample").forEach((chip) => {
      chip.addEventListener("click", () => {
        if (promptInput) {
          promptInput.value = chip.dataset.sample || "";
          promptInput.focus();
        }
      });
    });

    function renderWizardScenes(plan) {
      if (!scenesContainer) return;
      scenesContainer.innerHTML = "";
      if (!plan || !plan.scenes || !plan.scenes.length) {
        scenesContainer.innerHTML = `<div class="text-center text-muted p-4">No scenes generated.</div>`;
        return;
      }

      plan.scenes.forEach((sc, idx) => {
        const card = document.createElement("div");
        card.className = "p-3 rounded bg-dark border border-secondary text-white";
        card.innerHTML = `
          <div class="d-flex justify-content-between align-items-center mb-2">
            <div>
              <span class="badge bg-primary me-2">Scene ${sc.order || idx + 1}</span>
              <strong class="text-white">${escapeHtml(sc.name)}</strong>
              <small class="text-info ms-2">${sc.duration}s · Transition: ${escapeHtml(sc.transition || 'fade')}</small>
            </div>
            <button type="button" class="btn btn-xs btn-outline-warning wiz-regen-scene-btn" data-scene-id="${sc.scene_id || 'scene_' + (idx+1)}">
              <i class="bi bi-arrow-repeat me-1"></i>Regenerate Scene
            </button>
          </div>
          <div class="mb-2">
            <span class="text-muted small d-block">On-Screen Text:</span>
            <input type="text" class="inspector-input w-100 wiz-scene-text-input" value="${escapeHtml(sc.on_screen_text || '')}">
          </div>
          <div class="small text-muted">
            <strong>Narration Script:</strong> <em>"${escapeHtml(sc.narration || '')}"</em>
          </div>
          ${sc.media ? `<div class="small text-success mt-1"><i class="bi bi-image me-1"></i>Media Asset Attached</div>` : ''}
        `;

        // Text edit binding
        const txtInput = card.querySelector(".wiz-scene-text-input");
        if (txtInput) {
          txtInput.addEventListener("input", (e) => {
            sc.on_screen_text = e.target.value;
            if (sc.clips && sc.clips[0]) {
              sc.clips[0].text = e.target.value;
            }
          });
        }

        // Single scene regeneration
        const regenBtn = card.querySelector(".wiz-regen-scene-btn");
        if (regenBtn) {
          regenBtn.addEventListener("click", () => {
            if (!config.promptToVideoUrl) return;
            regenBtn.disabled = true;
            regenBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Regenerating...`;
            fetch(config.promptToVideoUrl, {
              method: "POST",
              headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
              body: JSON.stringify({
                action: "regenerate_scene",
                scene_id: sc.scene_id || `scene_${idx+1}`,
                prompt: promptInput ? promptInput.value.trim() : "",
                variation_index: Math.floor(Math.random() * 10) + 1
              })
            })
            .then((r) => r.json())
            .then((data) => {
              regenBtn.disabled = false;
              regenBtn.innerHTML = `<i class="bi bi-arrow-repeat me-1"></i>Regenerate Scene`;
              if (data.regenerated_scene) {
                plan.scenes[idx] = data.regenerated_scene;
                renderWizardScenes(plan);
                toast(`Scene ${idx+1} regenerated!`);
              }
            })
            .catch(() => {
              regenBtn.disabled = false;
              regenBtn.innerHTML = `<i class="bi bi-arrow-repeat me-1"></i>Regenerate Scene`;
              toast("Failed to regenerate scene", false);
            });
          });
        }

        scenesContainer.appendChild(card);
      });

      if (metaSpan) {
        metaSpan.textContent = `${plan.duration}s · ${plan.language || 'English'} · ${plan.aspect_ratio || '9:16'}`;
      }
      if (regenAllBtn) regenAllBtn.style.display = "inline-block";
      if (applyBtn) applyBtn.style.display = "inline-block";
    }

    if (generateBtn) {
      generateBtn.addEventListener("click", () => {
        const prompt = promptInput ? promptInput.value.trim() : "";
        if (!prompt) {
          toast("Please enter a video prompt description", false);
          return;
        }
        if (!config.promptToVideoUrl) return;

        generateBtn.disabled = true;
        generateBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Generating Plan...`;
        if (clarifyBox) clarifyBox.style.display = "none";

        const payload = {
          action: "plan",
          prompt: prompt,
          product_id: productSelect ? productSelect.value : null,
          discount_pct: discountInput && discountInput.value ? parseInt(discountInput.value) : null,
          language: langSelect && langSelect.value !== "auto" ? langSelect.value : null,
          duration: durSelect ? parseFloat(durSelect.value) : 15.0,
          aspect_ratio: ratioSelect ? ratioSelect.value : "9:16",
          style: styleSelect ? styleSelect.value : "commercial"
        };

        fetch(config.promptToVideoUrl, {
          method: "POST",
          headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        })
        .then((r) => r.json())
        .then((data) => {
          generateBtn.disabled = false;
          generateBtn.innerHTML = `<i class="bi bi-magic me-1"></i>Generate Structured Scene Plan`;

          if (data.needs_clarification) {
            if (clarifyBox) {
              clarifyBox.innerHTML = `<strong><i class="bi bi-question-circle me-1"></i>Clarification Needed:</strong> ${escapeHtml(data.question || 'Please provide more details')}`;
              clarifyBox.style.display = "block";
            }
            toast("Prompt needs clarification", false);
            return;
          }

          if (data.plan) {
            wizardPlan = data.plan;
            renderWizardScenes(wizardPlan);

            if (summaryBox && data.pricing) {
              const pNameEl = $("aiWizResolvedProduct");
              const pPriceEl = $("aiWizResolvedPrice");
              const pDiscEl = $("aiWizResolvedDiscount");
              if (pNameEl) pNameEl.textContent = data.pricing.product_name || "Custom Creative";
              if (pPriceEl) pPriceEl.textContent = data.pricing.sale_price_display || data.pricing.price_display || "₹499";
              if (pDiscEl) pDiscEl.textContent = data.pricing.discount_display || "Active";
              summaryBox.style.display = "flex";
            }
            toast("Structured scene plan generated!");
          }
        })
        .catch(() => {
          generateBtn.disabled = false;
          generateBtn.innerHTML = `<i class="bi bi-magic me-1"></i>Generate Structured Scene Plan`;
          toast("Failed to generate AI plan", false);
        });
      });
    }

    if (regenAllBtn) {
      regenAllBtn.addEventListener("click", () => {
        if (generateBtn) generateBtn.click();
      });
    }

    if (applyBtn) {
      applyBtn.addEventListener("click", () => {
        if (!wizardPlan || !config.promptToVideoUrl) return;
        applyBtn.disabled = true;
        applyBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Applying...`;

        fetch(config.promptToVideoUrl, {
          method: "POST",
          headers: { "X-CSRFToken": config.csrfToken, "Content-Type": "application/json" },
          body: JSON.stringify({
            action: "approve",
            plan: wizardPlan,
            prompt: promptInput ? promptInput.value.trim() : ""
          })
        })
        .then((r) => r.json())
        .then((data) => {
          applyBtn.disabled = false;
          applyBtn.innerHTML = `<i class="bi bi-check2-circle me-1"></i>Apply Scene Plan to Timeline`;
          if (data.status === "approved") {
            // Dismiss modal
            const modalEl = document.getElementById("aiVideoWizardModal");
            if (modalEl && window.bootstrap) {
              const modalInst = bootstrap.Modal.getInstance(modalEl);
              if (modalInst) modalInst.hide();
            }
            toast("AI Video Scene Plan applied to your project! Reloading timeline...");
            setTimeout(() => { window.location.reload(); }, 600);
          }
        })
        .catch(() => {
          applyBtn.disabled = false;
          applyBtn.innerHTML = `<i class="bi bi-check2-circle me-1"></i>Apply Scene Plan to Timeline`;
          toast("Failed to apply plan", false);
        });
      });
    }
  }

  // =========================================================
  // BOOTSTRAP INITIALIZATION
  // =========================================================

  function init() {
    bindEvents();
    initAiVideoWizard();
    initCaptions();
    initSmartResize();
    initAiVisualTools();
    initQuickCreate();
    initCrmTab();
    initAdsTab();
    initAudioTab();
    initVersionsTab();
    initThumbnailTab();
    initSocialPublishTab();
    initAutomationTab();
    initTemplates();
    setStudioMode("beginner");
    refreshAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
