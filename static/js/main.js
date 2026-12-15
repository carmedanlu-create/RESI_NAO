import { initAppUI } from "./init/initUI/initAppUI.js";
import { initAppForms } from "./init/initForms/initAppForms.js";

document.addEventListener("DOMContentLoaded", () => {
    initAppUI();
    initAppForms();
});

/* ========== SIAQ PANEL ========== */
function toggleMobileMenu() {
    var sidebar = document.getElementById("sidebar");
    var overlay = document.getElementById("sidebar-overlay");
    if (!sidebar) {
        console.error("No se encontró #sidebar");
        return;
    }
    sidebar.classList.toggle("open");
    if (overlay) {
        overlay.classList.toggle("show", sidebar.classList.contains("open"));
    }
}

function closeMobileMenu() {
    var sidebar = document.getElementById("sidebar");
    var overlay = document.getElementById("sidebar-overlay");
    if (sidebar) sidebar.classList.remove("open");
    if (overlay) overlay.classList.remove("show");
}

document.addEventListener("DOMContentLoaded", function () {
  // --- Menú hamburguesa ---
    var btn = document.getElementById("btn-menu");
    if (btn) {
        btn.addEventListener("click", function (e) {
            e.preventDefault();
            e.stopPropagation();
            toggleMobileMenu();
        });
    }
});

window.toggleMobileMenu = toggleMobileMenu;
window.closeMobileMenu = closeMobileMenu;
