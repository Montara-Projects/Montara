(() => {
    "use strict";

    const root = document.getElementById("public-email-auth");

    if (!root) return;

    const status = document.getElementById("email-auth-status");

    const forms = {
        login: document.getElementById("email-login-form"),
        register: document.getElementById("email-register-form"),
        "request-reset": document.getElementById("email-request-reset-form"),
        verify: document.getElementById("email-verify-form"),
        reset: document.getElementById("email-reset-form")
    };

    let token = new URLSearchParams(
        window.location.hash.slice(1)
    ).get("token");

    function show(view) {
        Object.entries(forms).forEach(([name, form]) => {
            form.hidden = name !== view;
        });

        status.textContent = "";
    }

    root.querySelectorAll("[data-auth-view]").forEach(button => {
        button.addEventListener("click", () => {
            show(button.dataset.authView);
        });
    });

    async function submit(form, route, payload, success) {
        const button = form.querySelector('[type="submit"]');

        button.disabled = true;
        status.textContent = "Please wait...";

        try {
            const response = await fetch(route, {
                method: "POST",
                credentials: "same-origin",
                cache: "no-store",
                redirect: "error",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            });

            if (response.status === 429) {
                status.textContent =
                    "Too many requests. Please try again later.";
                return;
            }

            if (!response.ok) {
                status.textContent =
                    "Unable to complete this request. Please try again.";
                return;
            }

            await response.json();

            form.reset();
            success();

        } catch {
            status.textContent =
                "Connection unavailable. Please try again.";
        } finally {
            button.disabled = false;
        }
    }

    function bind(view, route, success, needsToken = false) {
        const form = forms[view];

        form.addEventListener("submit", event => {
            event.preventDefault();

            const payload = Object.fromEntries(new FormData(form));

            if (needsToken) {
                if (!token) {
                    status.textContent = "Invalid or expired link.";
                    return;
                }

                payload.token = token;
            }

            submit(form, route, payload, success);
        });
    }

    bind("login", "/auth/email-login", () => {
        window.location.replace("/urano/v1/public/");
    });

    bind("register", "/auth/register", () => {
        status.textContent =
            "If registration is available, check your email.";
    });

    bind("request-reset", "/auth/request-reset", () => {
        status.textContent =
            "If the account exists, check your email.";
    });

    bind("verify", "/auth/verify-email", () => {
        token = null;
        show("login");
        status.textContent =
            "Account activated. You can now sign in.";
    }, true);

    bind("reset", "/auth/reset-password", () => {
        token = null;
        show("login");
        status.textContent =
            "Password updated. Please sign in again.";
    }, true);

    const activationPath =
        window.location.pathname.endsWith("/verify-email");

    const recoveryPath =
        window.location.pathname.endsWith("/reset-password");

    if (activationPath || recoveryPath) {
        const dialog = document.getElementById("guestAuth");

        if (dialog && !dialog.open) {
            dialog.showModal();
        }
    }

    if (token) {
        history.replaceState(
            null, "", window.location.pathname
        );

        if (window.location.pathname.endsWith("/verify-email")) {
            show("verify");
        } else if (
            window.location.pathname.endsWith("/reset-password")
        ) {
            show("reset");
        } else {
            token = null;
            show("login");
        }
    } else {
        show("login");

        if (activationPath || recoveryPath) {
            status.textContent = "Invalid or expired link.";
        }
    }
})();
