/* PATHMATE Core Utilities: Theme Toggle, Mobile Drawer, CSRF Fetch, Modals, Toasts */

window.PATHMATE = (function () {
  function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatINR(amount) {
    if (amount === null || amount === undefined || amount === "") return "Varies";
    var num = Math.round(Number(amount));
    if (Number.isNaN(num)) return "Varies";
    return "₹" + num.toLocaleString("en-IN");
  }

  function formatLPA(amount) {
    if (amount === null || amount === undefined) return "N/A";
    var lakhs = Number(amount) / 100000;
    if (Number.isNaN(lakhs)) return "N/A";
    var rounded = lakhs.toFixed(1).replace(/\.0$/, "");
    return "₹" + rounded + " LPA";
  }

  var SVG_ICONS = {
    x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    star: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    bookmark: '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"/>',
    "bookmark-filled": '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z" fill="currentColor"/>',
    "bookmark-check": '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2Z"/><path d="m9 10 2 2 4-4"/>',
    "alert-circle": '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "external-link": '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    "map-pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
    "badge-check": '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z"/><path d="m9 12 2 2 4-4"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>'
  };

  function svgIcon(name, size) {
    var s = size || 16;
    var path = SVG_ICONS[name] || SVG_ICONS.info;
    return (
      '<svg xmlns="http://www.w3.org/2000/svg" width="' + s + '" height="' + s + '" ' +
      'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" ' +
      'stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true">' +
      path + "</svg>"
    );
  }

  function dismissToast(toast) {
    if (!toast || toast.dataset.dismissing) return;
    toast.dataset.dismissing = "1";
    if (toast._timer) clearTimeout(toast._timer);
    toast.classList.add("is-leaving");
    setTimeout(function () {
      if (toast.parentNode) toast.remove();
    }, 180);
  }

  function showToast(message, type, opts) {
    var container = document.getElementById("toast-container");
    if (!container) return;
    var options = opts || {};
    var variant = type || "info";
    var dedupeKey = options.dedupeKey || (variant + ":" + message);

    // Prevent duplicate stacked popups
    container.querySelectorAll(".toast").forEach(function (existing) {
      if (existing.getAttribute("data-toast-key") === dedupeKey) {
        if (existing._timer) clearTimeout(existing._timer);
        existing.remove();
      }
    });
    while (container.children.length >= 3) {
      var oldest = container.firstElementChild;
      if (oldest._timer) clearTimeout(oldest._timer);
      oldest.remove();
    }

    var iconName = options.icon || (variant === "error" ? "alert-circle" : variant === "success" ? "badge-check" : "info");
    var toast = document.createElement("div");
    toast.className = "toast toast-" + variant;
    toast.setAttribute("role", "status");
    toast.setAttribute("data-toast-key", dedupeKey);
    toast.innerHTML =
      '<span class="toast-icon" aria-hidden="true">' + svgIcon(iconName, 17) + "</span>" +
      '<div style="flex:1">' + escapeHtml(message) + "</div>" +
      '<button type="button" class="btn-ghost btn-sm" aria-label="Dismiss notification" style="min-height:28px;padding:0.2rem 0.4rem;">' +
      svgIcon("x", 15) +
      "</button>";

    var closeBtn = toast.querySelector("button");
    closeBtn.addEventListener("click", function () {
      dismissToast(toast);
    });
    container.appendChild(toast);
    var duration = typeof options.duration === "number" ? options.duration : 3600;
    toast._timer = setTimeout(function () {
      dismissToast(toast);
    }, duration);
  }

  function syncBookmarkButtons(selector, saved, itemLabel) {
    document.querySelectorAll(selector).forEach(function (btn) {
      btn.setAttribute("aria-pressed", saved ? "true" : "false");
      btn.setAttribute(
        "aria-label",
        saved ? "Remove " + itemLabel + " from saved items" : "Save " + itemLabel
      );
      btn.removeAttribute("title");
      btn.innerHTML =
        svgIcon(saved ? "bookmark-filled" : "bookmark", 16) +
        "<span>" + (saved ? "Saved" : "Save") + "</span>";
      if (saved) {
        btn.classList.remove("just-saved");
        void btn.offsetWidth;
        btn.classList.add("just-saved");
      } else {
        btn.classList.remove("just-saved");
      }
    });
  }

  function syncModalSaveButton(btn, saved, capitalizedLabel) {
    if (!btn) return;
    btn.setAttribute("aria-pressed", saved ? "true" : "false");
    btn.innerHTML =
      svgIcon(saved ? "bookmark-filled" : "bookmark", 15) +
      "<span>" + (saved ? "Saved to Profile" : "Save " + capitalizedLabel) + "</span>";
  }

  async function toggleBookmark(opts) {
    try {
      var res = await apiFetch(opts.url, { method: "POST" });
      var saved = Boolean(res.saved);
      syncBookmarkButtons(opts.buttonSelector, saved, opts.itemLabel);
      var msg = res.message || (saved ? opts.savedMessage : "Removed from saved items");
      showToast(msg, saved ? "success" : "info", {
        icon: saved ? "bookmark-filled" : "bookmark",
        dedupeKey: "save-feedback",
      });
      return saved;
    } catch (err) {
      showToast(
        (err && err.message) || ("Could not update saved " + opts.itemLabel + "."),
        "error",
        { dedupeKey: "save-feedback-error" }
      );
      return null;
    }
  }

  async function apiFetch(url, options) {
    var opts = Object.assign({}, options || {});
    var headers = Object.assign(
      {
        Accept: "application/json",
        "X-CSRFToken": getCsrfToken(),
      },
      opts.headers || {}
    );
    if (opts.body && !(opts.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    opts.headers = headers;
    var response = await fetch(url, opts);
    var data = null;
    try {
      data = await response.json();
    } catch (e) {
      data = { ok: false, error: "Unexpected response from server." };
    }
    if (!response.ok) {
      var err = new Error((data && data.error) || "Request failed.");
      err.status = response.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  /* Theme management */
  function syncThemeIcons(theme) {
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      var sun = btn.querySelector("[data-theme-icon='sun']");
      var moon = btn.querySelector("[data-theme-icon='moon']");
      if (sun && moon) {
        if (theme === "dark") {
          sun.style.display = "inline-flex";
          moon.style.display = "none";
          btn.setAttribute("aria-label", "Switch to light mode");
          btn.setAttribute("title", "Switch to light mode");
        } else {
          sun.style.display = "none";
          moon.style.display = "inline-flex";
          btn.setAttribute("aria-label", "Switch to dark mode");
          btn.setAttribute("title", "Switch to dark mode");
        }
      }
    });
  }

  function applyTheme(theme) {
    var next = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("pathmate-theme", next);
    } catch (e) {}
    syncThemeIcons(next);
  }

  function initTheme() {
    var current = document.documentElement.getAttribute("data-theme") || "dark";
    syncThemeIcons(current);
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var now = document.documentElement.getAttribute("data-theme") || "dark";
        applyTheme(now === "dark" ? "light" : "dark");
      });
    });
  }

  /* Mobile navigation drawer */
  function initMobileNav() {
    var toggle = document.getElementById("mobile-nav-toggle");
    var drawer = document.getElementById("mobile-nav-drawer");
    if (!toggle || !drawer) return;

    function setOpen(open) {
      drawer.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      drawer.setAttribute("aria-hidden", open ? "false" : "true");
      document.body.style.overflow = open ? "hidden" : "";
    }

    toggle.addEventListener("click", function () {
      setOpen(!drawer.classList.contains("is-open"));
    });

    drawer.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        setOpen(false);
      });
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && drawer.classList.contains("is-open")) {
        setOpen(false);
      }
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth > 980 && drawer.classList.contains("is-open")) {
        setOpen(false);
      }
    });
  }

  /* Password visibility toggles */
  function initPasswordToggles() {
    document.querySelectorAll("[data-password-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = btn.getAttribute("data-password-toggle");
        var input = document.getElementById(targetId);
        if (!input) return;
        var isHidden = input.type === "password";
        input.type = isHidden ? "text" : "password";
        btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
      });
    });
  }

  /* Modal Manager */
  var activeModal = null;
  function openModal(modalId) {
    var overlay = document.getElementById(modalId);
    if (!overlay) return;
    overlay.classList.add("is-open");
    overlay.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    activeModal = overlay;
    var closeBtn = overlay.querySelector("[data-modal-close]");
    if (closeBtn) closeBtn.focus();
  }

  function closeModal(modalId) {
    var overlay = modalId ? document.getElementById(modalId) : activeModal;
    if (!overlay) return;
    overlay.classList.remove("is-open");
    overlay.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    activeModal = null;
  }

  function initModals() {
    document.querySelectorAll(".modal-overlay").forEach(function (overlay) {
      overlay.addEventListener("click", function (e) {
        if (e.target === overlay) {
          closeModal(overlay.id);
        }
      });
      overlay.querySelectorAll("[data-modal-close]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          closeModal(overlay.id);
        });
      });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && activeModal) {
        closeModal(activeModal.id);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    initMobileNav();
    initPasswordToggles();
    initModals();

    // Auto-show flashed alerts as subtle or dismissible banners
    document.querySelectorAll("[data-flash-dismiss]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var parent = btn.closest(".alert");
        if (parent) parent.remove();
      });
    });
  });

  function matchesSearchQuery(haystack, normalizedQuery) {
    if (!normalizedQuery) return true;
    var text = String(haystack || "").toLowerCase();
    if (!text) return false;
    var tokens = normalizedQuery.split(" ");
    for (var i = 0; i < tokens.length; i += 1) {
      if (tokens[i] && text.indexOf(tokens[i]) === -1) return false;
    }
    return true;
  }

  function bindDirectorySearch(opts) {
    var input = opts.input;
    var clearBtn = opts.clearBtn;
    var grid = opts.grid;
    var countEl = opts.countEl;
    var attr = opts.searchAttr;
    var onUpdate = opts.onUpdate;

    function filter() {
      var raw = input ? input.value.trim() : "";
      var normalized = raw.toLowerCase().replace(/\s+/g, " ");
      if (clearBtn) {
        clearBtn.style.display = raw.length ? "grid" : "none";
      }
      var cards = grid ? grid.querySelectorAll("article.card") : [];
      var visibleCount = 0;
      for (var i = 0; i < cards.length; i += 1) {
        var card = cards[i];
        var haystack = card.getAttribute(attr) || card.textContent || "";
        var match = matchesSearchQuery(haystack, normalized);
        card.style.display = match ? "" : "none";
        if (match) visibleCount += 1;
      }
      if (countEl) countEl.textContent = String(visibleCount);
      if (typeof onUpdate === "function") {
        onUpdate({ visibleCount: visibleCount, totalCards: cards.length, rawQuery: raw });
      }
    }

    function reset(focusInput) {
      if (input) {
        input.value = "";
        if (focusInput) input.focus();
      }
      filter();
    }

    if (input) {
      input.addEventListener("input", filter);
      input.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && input.value.trim()) {
          e.preventDefault();
          reset(false);
        }
      });
    }
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        reset(true);
      });
    }

    return { filter: filter, reset: reset };
  }

  return {
    apiFetch: apiFetch,
    showToast: showToast,
    openModal: openModal,
    closeModal: closeModal,
    escapeHtml: escapeHtml,
    formatINR: formatINR,
    formatLPA: formatLPA,
    svgIcon: svgIcon,
    syncBookmarkButtons: syncBookmarkButtons,
    syncModalSaveButton: syncModalSaveButton,
    toggleBookmark: toggleBookmark,
    matchesSearchQuery: matchesSearchQuery,
    bindDirectorySearch: bindDirectorySearch,
  };
})();
