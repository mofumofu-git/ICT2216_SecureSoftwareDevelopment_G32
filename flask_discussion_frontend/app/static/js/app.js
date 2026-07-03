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

    function initializePasswordRequirements() {
        const checks = {
            length: (value) => value.length >= 8 && value.length <= 64,
            lowercase: (value) => /[a-z]/.test(value),
            uppercase: (value) => /[A-Z]/.test(value),
            number: (value) => /\d/.test(value),
            special: (value) => /[^A-Za-z0-9\s]/.test(value),
        };

        document.querySelectorAll("[data-password-input]").forEach((input) => {
            const requirementsId = input.getAttribute("aria-describedby");
            const requirements = requirementsId ? document.getElementById(requirementsId) : null;
            if (!requirements) {
                return;
            }

            function updateRequirements() {
                Object.entries(checks).forEach(([rule, check]) => {
                    const item = requirements.querySelector(`[data-password-rule="${rule}"]`);
                    if (!item) {
                        return;
                    }
                    const isMet = check(input.value);
                    item.classList.toggle("is-met", isMet);
                    item.setAttribute("aria-label", `${isMet ? "Met" : "Not met"}: ${item.textContent}`);
                });
            }

            input.addEventListener("input", updateRequirements);
            updateRequirements();
        });
    }

    function startPasswordResetCountdown() {
        const countdown = document.querySelector("[data-reset-countdown]");
        if (!countdown) {
            return;
        }

        let secondsRemaining = Number.parseInt(countdown.dataset.secondsRemaining, 10);
        if (!Number.isFinite(secondsRemaining)) {
            return;
        }

        const form = countdown.closest(".login-card")?.querySelector("form");
        const expiredMessage = document.querySelector("[data-reset-expired-message]");

        function render() {
            const safeSeconds = Math.max(0, secondsRemaining);
            const minutes = Math.floor(safeSeconds / 60);
            const seconds = safeSeconds % 60;
            countdown.textContent = `${minutes}:${String(seconds).padStart(2, "0")}`;

            if (safeSeconds === 0) {
                if (form) {
                    form.hidden = true;
                }
                if (expiredMessage) {
                    expiredMessage.hidden = false;
                }
                return false;
            }
            return true;
        }

        if (!render()) {
            return;
        }
        const timer = window.setInterval(() => {
            secondsRemaining -= 1;
            if (!render()) {
                window.clearInterval(timer);
            }
        }, 1000);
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

    initializePasswordRequirements();
    startPasswordResetCountdown();
}());
