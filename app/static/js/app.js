(() => {
    const body = document.body;
    const toggle = document.querySelector("[data-sidebar-toggle]");
    const closeControls = document.querySelectorAll("[data-sidebar-close]");
    const backdrop = document.querySelector(".sidebar-backdrop");

    if (!toggle || !backdrop) return;

    const closeSidebar = () => {
        body.classList.remove("sidebar-open");
        backdrop.classList.remove("is-visible");
        toggle.setAttribute("aria-expanded", "false");
    };

    const openSidebar = () => {
        body.classList.add("sidebar-open");
        backdrop.classList.add("is-visible");
        toggle.setAttribute("aria-expanded", "true");
    };

    toggle.addEventListener("click", () => {
        if (body.classList.contains("sidebar-open")) {
            closeSidebar();
        } else {
            openSidebar();
        }
    });

    closeControls.forEach((control) => {
        control.addEventListener("click", closeSidebar);
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") closeSidebar();
    });

    window.addEventListener("resize", () => {
        if (window.innerWidth > 900) closeSidebar();
    });
})();
