(() => {
  const STORAGE_KEY = "billentra_ux_mode";
  const VALID_MODES = new Set(["beginner", "advanced", "super_advanced"]);

  function applyMode(mode) {
    const safeMode = VALID_MODES.has(mode) ? mode : "beginner";
    document.querySelectorAll("[data-smart-page]").forEach((root) => {
      root.setAttribute("data-smart-mode", safeMode);
      root.dispatchEvent(new CustomEvent("billentra:smart-mode-change", {
        detail: { mode: safeMode },
      }));
    });
    document.querySelectorAll(".smart-mode-btn").forEach((btn) => {
      const isActive = btn.getAttribute("data-mode") === safeMode;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-pressed", isActive ? "true" : "false");
    });
    try {
      localStorage.setItem(STORAGE_KEY, safeMode);
    } catch (_) {}
  }

  document.addEventListener("DOMContentLoaded", () => {
    let saved = "beginner";
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (VALID_MODES.has(stored)) saved = stored;
    } catch (_) {}

    // If super_advanced button is not rendered (unauthorized), fall back to advanced/beginner
    if (saved === "super_advanced" && !document.querySelector('.smart-mode-btn[data-mode="super_advanced"]')) {
      saved = "advanced";
    }
    applyMode(saved);

    document.querySelectorAll(".smart-mode-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyMode(btn.getAttribute("data-mode"));
      });
    });
  });

  window.BillentraSmartPage = { applyMode };
})();
