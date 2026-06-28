(function () {
    "use strict";

    function setModalVisibility(id, visible) {
        const modal = document.getElementById(id);
        if (modal) {
            modal.hidden = !visible;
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

        if (event.target.classList.contains("modal-backdrop")) {
            event.target.hidden = true;
        }
    });

    document.addEventListener("submit", (event) => {
        const message = event.target.dataset.confirm;
        if (message && !window.confirm(message)) {
            event.preventDefault();
        }
    });
}());
