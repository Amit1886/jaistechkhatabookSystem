(() => {
  "use strict";
  const DB_NAME = "billentra_studio_drafts_v1";
  const STORE_NAME = "drafts";
  const SCHEMA_VERSION = "jaistech.studio.draft.v1";

  function buildKey(userId, projectId) {
    if (userId === null || userId === undefined || userId === "" || !projectId) return null;
    return `${String(userId)}:${String(projectId)}`;
  }

  function isValidDraft(record, userId, projectId) {
    if (!record || typeof record !== "object") return false;
    if (record.schema !== SCHEMA_VERSION) return false;
    if (String(record.userId) !== String(userId)) return false;
    if (String(record.projectId) !== String(projectId)) return false;
    if (!record.scene || typeof record.scene !== "object") return false;
    if (!Array.isArray(record.scene.elements)) return false;
    return true;
  }

  function openDb() {
    return new Promise((resolve, reject) => {
      if (typeof indexedDB === "undefined") {
        reject(new Error("IndexedDB unavailable"));
        return;
      }
      const req = indexedDB.open(DB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          db.createObjectStore(STORE_NAME, { keyPath: "key" });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error || new Error("IndexedDB open failed"));
    });
  }

  async function idbGet(key) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readonly");
      const req = tx.objectStore(STORE_NAME).get(key);
      req.onsuccess = () => resolve(req.result || null);
      req.onerror = () => reject(req.error);
    });
  }

  async function idbPut(record) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      const req = tx.objectStore(STORE_NAME).put(record);
      req.onsuccess = () => resolve(true);
      req.onerror = () => reject(req.error);
    });
  }

  async function idbDelete(key) {
    const db = await openDb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      const req = tx.objectStore(STORE_NAME).delete(key);
      req.onsuccess = () => resolve(true);
      req.onerror = () => reject(req.error);
    });
  }

  function lsGet(key) {
    try {
      const raw = window.localStorage.getItem(`${DB_NAME}:${key}`);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function lsPut(key, record) {
    try {
      window.localStorage.setItem(`${DB_NAME}:${key}`, JSON.stringify(record));
      return true;
    } catch (_) {
      return false;
    }
  }

  function lsDelete(key) {
    try {
      window.localStorage.removeItem(`${DB_NAME}:${key}`);
      return true;
    } catch (_) {
      return false;
    }
  }

  async function saveDraft(userId, projectId, serverUpdatedAt, scene) {
    const key = buildKey(userId, projectId);
    if (!key) return false;
    const record = {
      schema: SCHEMA_VERSION,
      key,
      userId: String(userId),
      projectId: String(projectId),
      savedAt: Date.now(),
      serverUpdatedAt: Number(serverUpdatedAt || 0),
      scene: {
        title: scene.title || "Untitled design",
        width: Number(scene.width || 1080),
        height: Number(scene.height || 1080),
        background_color: scene.background_color || "#FFFFFF",
        metadata: scene.metadata && typeof scene.metadata === "object" ? scene.metadata : {},
        pages: Array.isArray(scene.pages) ? scene.pages : [],
        elements: Array.isArray(scene.elements) ? scene.elements : [],
      },
    };
    try {
      await idbPut(record);
      return true;
    } catch (_) {
      return lsPut(key, record);
    }
  }

  async function loadDraft(userId, projectId, serverUpdatedAt) {
    const key = buildKey(userId, projectId);
    if (!key) return null;
    let record = null;
    try {
      record = await idbGet(key);
    } catch (_) {
      record = lsGet(key);
    }
    if (!isValidDraft(record, userId, projectId)) return null;
    if (Number(serverUpdatedAt || 0) > Number(record.savedAt || 0)) {
      return null;
    }
    return record;
  }

  async function clearDraft(userId, projectId) {
    const key = buildKey(userId, projectId);
    if (!key) return false;
    try {
      await idbDelete(key);
    } catch (_) {
      // ignore and also clear localStorage fallback
    }
    lsDelete(key);
    return true;
  }

  window.StudioDrafts = {
    SCHEMA_VERSION,
    buildKey,
    isValidDraft,
    saveDraft,
    loadDraft,
    clearDraft,
  };
})();
