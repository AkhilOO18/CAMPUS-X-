function toggleSidebar() {
    const sidebar = document.getElementById("sidebar");
    if (sidebar) sidebar.classList.toggle("sidebar-open");
}

// Automatically dismiss flash messages after a short delay.
window.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".flash").forEach((message) => {
        window.setTimeout(() => {
            message.classList.add("flash-hide");
            window.setTimeout(() => message.remove(), 350);
        }, 4500);
    });
});
