/**
 * SmartHire Interactive UI Helpers
 * - Dynamic repeatable form sections (education, experience, projects, certifications)
 * - Auto-dismissible alert helper
 */

document.addEventListener("DOMContentLoaded", () => {
  // Attach add/remove handlers for dynamic profile entry containers
  document.querySelectorAll("[data-repeater-add]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-repeater-add");
      const container = document.getElementById(targetId);
      const template = document.getElementById(`${targetId}-template`);
      if (container && template) {
        const clone = template.content.cloneNode(true);
        container.appendChild(clone);
      }
    });
  });

  document.addEventListener("click", (event) => {
    const removeBtn = event.target.closest("[data-repeater-remove]");
    if (removeBtn) {
      const row = removeBtn.closest("[data-repeater-row]");
      if (row) {
        row.remove();
      }
    }
  });
});
