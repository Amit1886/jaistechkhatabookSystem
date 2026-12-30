(() => {
  const editor = document.querySelector("[data-party-editor]");
  const form = editor?.querySelector("form");
  if (!editor || !form) return;

  const message = editor.querySelector("[data-action-message]");
  let dirty = false;
  form.addEventListener("input", () => { dirty = true; });
  form.addEventListener("change", () => { dirty = true; });
  form.addEventListener("submit", () => { dirty = false; });
  editor.querySelector("[data-quit]")?.addEventListener("click", (event) => {
    const confirmMsg = (typeof gettext === "function") ? gettext("Discard unsaved party changes?") : "Discard unsaved party changes?";
    if (dirty && !window.confirm(confirmMsg)) event.preventDefault();
  });
  editor.querySelector("[data-gstin-check]")?.addEventListener("click", () => {
    const gstin = (form.elements.gst?.value || "").trim().toUpperCase();
    const validFormat = /^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/.test(gstin);
    if (message) message.textContent = !gstin
      ? "Enter a GSTIN to check its format. Online verification is not configured."
      : validFormat
        ? "GSTIN format looks valid. Online registration status was not checked because no provider is configured."
        : "GSTIN format is invalid. Check the 15-character GSTIN and try again.";
  });
  editor.querySelector("[data-distance-check]")?.addEventListener("click", () => {
    if (message) message.textContent = "Distance lookup is unavailable: no routing provider is configured. Enter a verified distance manually.";
  });
})();
