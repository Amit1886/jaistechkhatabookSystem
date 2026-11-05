# VIDEO STUDIO FEATURE MATRIX
**Project:** JaisTech KhataBook / Billentra — Video Studio  
**Target:** `/video-studio/projects/2/`  
**Classification Guide:**
- **A** = Fully working
- **B** = Working but needs redesign
- **C** = Partially working
- **D** = Broken
- **E** = Placeholder
- **F** = Missing
- **G** = Duplicate

---

## 1. Core Architecture & Routing

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Project Editor Route** | `khatapro/urls.py`, `video_studio/urls.py` | `VideoProject` | `VideoProjectEditorView` | `editor.html` | **A** | Route `/video-studio/projects/<pk>/` properly resolves to `video_studio:editor`. (Legacy redirect in `khatapro/urls.py` is shadowed by the namespace inclusion). | Django URLs, User Auth | Preserve route mapping. |
| **Scene Data Serialization** | `video_studio/views.py`, `editor.html` | `VideoProject`, `VideoClip` | `VideoProjectEditorView` | `window.REEL_SCENE = {{ scene\|safe }};` | **D** | `scene` is passed as raw Python dict to Django template `{{ scene\|safe }}`. If strings contain quotes or Python literals (`True`/`False`/`None`), or unicode characters, it risks JavaScript runtime parse syntax errors or template rendering issues. | `VideoProjectSerializer`, JSON serializer | Pass serialized JSON safely using `json.dumps` or `<script id="scene-data" type="application/json">` / `json_script`. |
| **Project CRUD API** | `video_studio/views.py`, `video_studio/urls.py` | `VideoProject` | `VideoProjectListView`, `VideoProjectCreateView`, `VideoProjectDuplicateView`, `VideoProjectDeleteView` | `project_list.html` | **A** | Create, list, duplicate, and delete endpoints work on backend. | Django ORM, Auth | Preserve existing endpoints. |

---

## 2. Canvas & Viewport

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Canvas HTML5 Rendering** | `reel_editor.js` | N/A | None (client canvas) | `<canvas id="reelCanvas">` | **B** | Renders background color, gradient sheen, image placeholders, video stream blocks, and text overlays with typewriter/pop/slide animations. But canvas is confined inside a static `.phone-mockup` with 55vh max-height. | HTML5 Canvas 2D | Expand canvas to fit modern studio viewport; support dynamic zoom, fit-to-screen, and full-screen view. |
| **Aspect Ratio Presets** | `reel_editor.js`, `editor.html` | `VideoProject` (width, height, metadata) | `VideoProjectSceneView` | `.aspect-btn` (9:16, 1:1, 16:9) | **C** | Only supports 3 presets (9:16, 1:1, 16:9). Missing 4:5 (Instagram portrait) and custom aspect ratios. | CSS & JS state | Add 4:5 preset and custom aspect ratio controls. |
| **Canvas Alignment & Guides** | `reel_editor.js` | N/A | N/A | Missing | **F** | Grid lines, alignment guides, snapping to center/edges, and title/action safe areas are missing. | Canvas 2D | Implement non-intrusive toggleable grid, center alignment crosshairs, and safe margin overlays. |
| **Direct Canvas Selection & Transform** | `reel_editor.js` | `VideoClip` (style) | N/A | Canvas click | **F** | Cannot click directly on canvas elements to select, move, scale, or rotate layers. Layers can only be moved on the timeline. | Pointer events on Canvas | Add interactive layer bounds detection, bounding box selection, and dragging directly on canvas. |

---

## 3. Scene Management System

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Scene Data Structure** | `video_studio/models.py` | `VideoProject.metadata` | `VideoProjectSceneView` | `metadata.scenes` | **C** | Default metadata has `{"scenes": [{"id": "scene_1", "name": "Scene 1", "duration": 6.0}]}`. But scenes are not first-class tabs or timeline segments in UI. | `VideoProject.metadata` | Preserve metadata scene schema; build dedicated scene ribbon/strip with add, duplicate, reorder, delete, duration change. |
| **Scene Switching & Sequencing** | `reel_editor.js` | `VideoProject` | `VideoProjectSceneView` | Missing UI | **E** | Left drawer only has a placeholder "Add 3s Scene" button that simply appends a text clip to the end of the timeline. | `reel_editor.js` | Implement scene management bar with scene cards, thumbnail previews, per-scene duration and transitions. |
| **Empty / Corrupted Scene Handling** | `reel_editor.js` | `VideoProject` | `VideoProjectSceneView` | `reel_editor.js` | **C** | If a project has 0 clips or empty scene array, canvas renders blank frame without friendly empty-state guidance. | Client state | Add robust empty-state placeholder and default clip initialization if empty. |

---

## 4. Layer & Clip System

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Clip Types Support** | `video_studio/models.py`, `reel_editor.js` | `VideoClip` | `VideoProjectSceneView` | Text, Image, Video, Audio | **B** | Supports text, image, video, and audio clips. Clip start time, duration, and order are stored. | Models & Canvas | Preserve existing data structures; add lock, hide, duplicate, and z-index reorder support. |
| **Clip Inspector (Properties Panel)** | `reel_editor.js`, `editor.html` | `VideoClip` | None / Client | `id="inspectorContent"` vs `id="clipInspector"` | **D** | **CRITICAL BUG**: `reel_editor.js` line 409 looks for `$("inspectorContent")`. In `editor.html` line 386 the div ID is `clipInspector`. `inspectorContent` is always `null`, so clip property controls (text, font size, color, animation, timing, transition) are never displayed when selecting a clip! | DOM ID binding | Fix DOM container binding and build a rich contextual inspector for text, media, audio, and scene layers. |
| **Layer Ordering & Stacking** | `reel_editor.js` | `VideoClip.order` | `VideoProjectSceneView` | Timeline rows | **C** | Clips are split into two fixed rows: `mediaTrackRow` and `textTrackRow`. Free layer reordering, layer locking, and layer hiding are not implemented. | Timeline UI | Add track layer controls: visibility toggle (eye icon), lock toggle (padlock), reordering, and duplicate. |
| **Transitions & Animations** | `video_studio/models.py`, `reel_editor.js` | `VideoClip.transition`, `VideoClip.style.animation` | `VideoProjectSceneView` | Effects Tab / Canvas render | **B** | Cut, fade transitions and pop, slide_up, typewriter text animations exist in canvas render. Need preview in inspector and smoother easing. | Canvas requestAnimationFrame | Enhance transition rendering (crossfade, slide, dissolve, zoom) and integrate seamlessly into clip inspector. |

---

## 5. Timeline & Playback

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Playback Engine** | `reel_editor.js` | N/A | None | Transport controls (Play/Pause, Step, Jump) | **A** | Transport controls (play, pause, step forward/backward 0.5s, jump to start/end) and timecode display work smoothly. | `requestAnimationFrame` | Preserve transport engine; add keyboard shortcut hints and frame-accurate scrubber. |
| **Timeline Scrubber & Ruler** | `reel_editor.js` | N/A | None | `#timelineRuler`, `#timelinePlayhead` | **A** | Dragging playhead across ruler scrubs timecode accurately and updates canvas frame. | Pointer events | Preserve and refine scrubber visuals and time markers. |
| **Clip Drag & Trim Handles** | `reel_editor.js` | `VideoClip` | `scheduleSave` | Left & right handles | **A** | Pointer drag for moving clip along timeline and left/right handles for trimming start and end times are functional. | DOM Pointer events | Preserve and polish styling of trim handles and drag feedback. |
| **Timeline Zoom** | `reel_editor.js` | N/A | None | Zoom in/out buttons | **A** | Zoom modifies `zoomPixelsPerSecond` (30px to 200px) and re-renders timeline accurately. | CSS & JS | Keep zoom controls; add Ctrl+Wheel zooming. |

---

## 6. Save & Persistence Engine

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Manual Save** | `reel_editor.js`, `views.py` | `VideoProject`, `VideoClip` | `VideoProjectSceneView` (POST) | `#saveReelBtn`, `#saveStatusPill` | **A** | Manual save sends full project state, clips, duration, and metadata to backend via JSON POST. | CSRF, Django Auth | Preserve endpoint and payload format. |
| **Autosave** | `reel_editor.js` | `VideoProject`, `VideoClip` | `VideoProjectSceneView` (POST) | Debounced `scheduleSave` | **A** | 1200ms debounce saves changes automatically upon clip edit, move, or trim. | Fetch API | Preserve debounce logic; add explicit "Unsaved changes" indicator when dirty. |
| **Save Status Indicator** | `reel_editor.js`, `editor.html` | N/A | N/A | `#saveStatusPill` | **B** | Status switches between "Unsaved", "Saving...", "Saved", "Save error". Needs cleaner modern pill design with timestamp. | CSS | Redesign status badge to show subtle animated cloud indicator and "All changes saved". |
| **Undo / Redo** | N/A | N/A | N/A | Topbar buttons | **F** | Undo and Redo actions are missing from the topbar and editor state. | Client State History Stack | Implement immutable state snapshot stack (up to 30 steps) for Undo (Ctrl+Z) and Redo (Ctrl+Y / Ctrl+Shift+Z). |

---

## 7. Media & Asset Management

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Media Upload (Images / Video)** | `views.py`, `reel_editor.js` | Filesystem (`MEDIA_ROOT/video_studio`) | `UploadMediaView` | `#dropZone`, `#fileInput`, `#dragOverlay` | **A** | Multipart file upload up to 100MB works and returns URL. Drag and drop overlay exists. | Django File Storage | Preserve upload pipeline; enable clicking uploaded item to add directly to timeline. |
| **Audio Library & Upload** | `views.py`, `models.py`, `reel_editor.js` | `Audio` | `AudioBrowseView`, `AudioUploadView`, `AudioDeleteView` | Audio Tab | **A** | Uploading MP3/WAV, categorizing by music/sfx/voiceover, listing, and deleting audios are implemented. | Media storage | Preserve and enhance audio wave preview / duration display. |
| **Product Catalog Integration** | `views.py`, `reel_editor.js` | `commerce.Product` | `BrowseProductsView` | DB Tab & `#dbBrowseModal` | **A** | Queries store products with live search by name/SKU, inserts product name and price tag into video clip. | `commerce` app | Preserve integration; format product badge overlays with image thumbnails. |
| **Brand Kit Integration** | `content_studio.models` | `BrandKit` | Missing endpoint in `video_studio` | Missing tab/view | **F** | Brand kits exist in `content_studio` (logo, colors, fonts), but Video Studio has no Brand tab to quickly apply brand colors and logo. | `content_studio.BrandKit` | Add Brand Kit tab in left drawer pulling user's brand kits to apply palette with 1-click. |

---

## 8. Export & Rendering

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Client-Side Video Export** | `reel_editor.js` | N/A | None (browser) | `#exportReelBtn`, `#exportProgressModal` | **A** | Frame-by-frame canvas capture using `MediaRecorder` at 30fps exporting WebM video with progress bar. | HTML5 MediaRecorder | Preserve and polish export pipeline with resolution selection (720p, 1080p). |
| **Server-Side Video Export** | `views.py` | `VideoProject.status` | `VideoProjectExportView` | GET `?format=json` or `format=html` | **C** | Only exports JSON definition or barebones HTML stub; does not perform FFmpeg server-side render. Client-side WebM export is the primary functioning renderer. | Server FFmpeg / Celery | Maintain client-side export as primary instant export; keep JSON export for backup. |

---

## 9. Sharing & Marketing Workflows

| Feature | File(s) | Model | View / API | Frontend | Current Status | Problem / Defect | Dependency | Recommended Action |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **Multi-Channel Share** | `views.py`, `reel_editor.js` | `VideoProject` | `ShareProjectView` | `#shareProjectModal` | **A** | Dispatches video project share link via WhatsApp, SMS, and Email using integrated services. | WhatsApp/SMS gateway | Preserve multi-channel sharing dialog. |
| **CRM Contact Tagging** | `views.py`, `models.py` | `ProjectContact` | `ProjectContactListView`, `ProjectContactDeleteView` | CRM Tab | **A** | Links customers, leads, vendors, and staff to video project. | ContentType framework | Preserve CRM linkage. |
| **Ad Campaign Tracking** | `views.py`, `models.py` | `ProjectCampaign` | `ProjectCampaignListView`, `ProjectCampaignDeleteView` | Ads Tab | **A** | Links Facebook, Instagram, Google, WhatsApp campaigns to the video project. | ContentType framework | Preserve Ads campaign management. |

---

## Summary of Findings & Action Plan

1. **Working & Preserved (Grade A):**
   - Project List & CRUD views (`VideoProjectListView`, `VideoProjectCreateView`, `VideoProjectDuplicateView`, `VideoProjectDeleteView`)
   - Manual & Auto Save API (`VideoProjectSceneView` POST)
   - Media upload pipeline (`UploadMediaView`)
   - Audio upload, listing, and delete (`AudioBrowseView`, `AudioUploadView`, `AudioDeleteView`)
   - Product catalog search and insertion (`BrowseProductsView`)
   - Transport controls & playback animation loop (`reel_editor.js`)
   - Timeline scrubber, ruler, clip dragging, and clip trimming handles
   - Client-side WebM frame-by-frame export (`exportVideo`)
   - Multi-channel sharing (`ShareProjectView`) and CRM/Ads tracking

2. **Broken & Critical Bugs to Fix Immediately (Grade D):**
   - **Inspector Panel Broken:** DOM ID mismatch (`$("inspectorContent")` vs `clipInspector`). Clip property inputs are never rendered when selecting a clip!
   - **Template JSON Serialization:** In `editor.html`, `window.REEL_SCENE = {{ scene|safe }};` outputs python repr (single quotes, python literals) instead of valid JSON, risking JS syntax errors on special characters.

3. **Partially Working & Needing UX Upgrade (Grade B & C):**
   - **Canvas Viewport:** Needs flexible responsive scaling, zoom controls (50%, 75%, 100%, Fit), 4:5 aspect ratio, and alignment guides/safe areas.
   - **Scene System:** Needs visible scene tabs/strip on top of the timeline supporting Scene Duration, Scene Duplicate, Scene Reorder, and Scene Transitions.
   - **Layers:** Needs lock, hide, duplicate, and z-index reorder support.
   - **Inspector:** Needs sleek modern property controls for typography, colors, animations, alignments, media volume/loop, and shadow/stroke.
   - **Undo / Redo:** Needs client-side history stack.
   - **Brand Kit:** Connect existing `content_studio.BrandKit` to Video Studio so users can inject brand colors/logo with 1 click.
