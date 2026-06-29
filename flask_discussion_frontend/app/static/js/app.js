(function () {
    "use strict";

    function setModalVisibility(id, visible) {
        const modal = document.getElementById(id);
        if (modal) {
            modal.hidden = !visible;
        }
    }

    function closeNavigation() {
        const nav = document.getElementById("discussion-navigation");
        const toggle = document.querySelector(".menu-toggle");
        if (nav) {
            nav.classList.remove("is-open");
            nav.querySelectorAll("details[open]").forEach((group) => group.removeAttribute("open"));
        }
        if (toggle) {
            toggle.setAttribute("aria-expanded", "false");
        }
    }

    document.addEventListener("click", (event) => {
        const openButton = event.target.closest("[data-modal-open]");
        if (openButton) {
            setModalVisibility(openButton.dataset.modalOpen, true);
            return;
        }

        const closeButton = event.target.closest("[data-modal-close]");
        if (closeButton) {
            setModalVisibility(closeButton.dataset.modalClose, false);
            return;
        }

        const menuToggle = event.target.closest(".menu-toggle");
        if (menuToggle) {
            const nav = document.getElementById(menuToggle.getAttribute("aria-controls"));
            if (nav) {
                const shouldOpen = menuToggle.getAttribute("aria-expanded") !== "true";
                menuToggle.setAttribute("aria-expanded", String(shouldOpen));
                nav.classList.toggle("is-open", shouldOpen);
            }
            return;
        }

        if (event.target.classList.contains("modal-backdrop")) {
            event.target.hidden = true;
        }

        if (
            !event.target.closest(".site-header") &&
            document.getElementById("discussion-navigation")?.classList.contains("is-open")
        ) {
            closeNavigation();
        }
    });

    document.addEventListener("submit", (event) => {
        const message = event.target.dataset.confirm;
        if (message && !window.confirm(message)) {
            event.preventDefault();
        }
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            closeNavigation();
        }
    });
}());
