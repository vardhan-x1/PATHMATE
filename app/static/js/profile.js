/* Account Settings & Saved Information Interactions */

(function () {
  function initAccountSettings() {
    var root = document.querySelector(".settings-workspace");
    if (!root || root.getAttribute("data-pm-bound") === "1") return;
    root.setAttribute("data-pm-bound", "1");

    var currentTheme = document.documentElement.getAttribute("data-theme") || "dark";
    root.querySelectorAll("[data-theme-choice]").forEach(function (btn) {
      var active = btn.getAttribute("data-theme-choice") === currentTheme;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");

      btn.addEventListener("click", function () {
        var choice = btn.getAttribute("data-theme-choice") || "dark";
        if (window.PATHMATE && typeof window.PATHMATE.applyTheme === "function") {
          window.PATHMATE.applyTheme(choice);
        } else {
          document.documentElement.setAttribute("data-theme", choice);
          try {
            localStorage.setItem("pathmate-theme", choice);
          } catch (e) {}
        }
        window.PATHMATE.showToast(
          choice === "light" ? "Light Paper theme applied." : "Dark Sage theme applied.",
          "success"
        );
      });
    });

    var emailForm = document.getElementById("email-change-form");
    var sendOtpBtn = document.getElementById("sec-send-email-otp");
    var newEmailInput = document.getElementById("sec-new-email");
    var otpInput = document.getElementById("sec-email-otp");

    if (sendOtpBtn && emailForm) {
      sendOtpBtn.addEventListener("click", async function () {
        var newEmail = (newEmailInput.value || "").trim();
        if (!newEmail) {
          window.PATHMATE.showToast("Please enter your new email address first.", "warning");
          return;
        }
        sendOtpBtn.disabled = true;
        sendOtpBtn.textContent = "Sending...";
        try {
          var res = await window.PATHMATE.apiFetch(emailForm.getAttribute("data-send-url"), {
            method: "POST",
            body: { new_email: newEmail },
          });
          if (!res.ok) {
            window.PATHMATE.showToast((res.data && res.data.error) || "Failed to send OTP.", "danger");
          } else {
            window.PATHMATE.showToast(res.data.message || "OTP sent to your new email.", "success");
          }
        } catch (err) {
          window.PATHMATE.showToast("Network error sending OTP.", "danger");
        } finally {
          sendOtpBtn.disabled = false;
          sendOtpBtn.textContent = "Send OTP";
        }
      });
    }

    if (emailForm) {
      emailForm.addEventListener("submit", async function (e) {
        e.preventDefault();
        var newEmail = (newEmailInput.value || "").trim();
        var otp = (otpInput.value || "").trim();
        if (!newEmail || !otp) {
          window.PATHMATE.showToast("Enter both your new email and the 6-digit OTP.", "warning");
          return;
        }
        try {
          var res = await window.PATHMATE.apiFetch(emailForm.getAttribute("data-verify-url"), {
            method: "POST",
            body: { new_email: newEmail, otp: otp },
          });
          if (!res.ok) {
            window.PATHMATE.showToast((res.data && res.data.error) || "Invalid OTP.", "danger");
            return;
          }
          window.PATHMATE.showToast(res.data.message || "Email updated!", "success");
          document.querySelectorAll(".profile-email-text, .pm-popover-email").forEach(function (el) {
            el.textContent = res.data.email;
          });
          newEmailInput.value = "";
          otpInput.value = "";
        } catch (err) {
          window.PATHMATE.showToast("Network error verifying email.", "danger");
        }
      });
    }

    initDeleteAccountModal();
  }

  function initDeleteAccountModal() {
    var openBtn = document.getElementById("delete-account-open-btn");
    var modal = document.getElementById("delete-account-modal");
    var form = document.getElementById("delete-account-form");
    var pwInput = document.getElementById("delete-account-password");
    var pwToggle = document.getElementById("delete-account-pw-toggle");
    var errorBox = document.getElementById("delete-account-error");
    var errorText = document.getElementById("delete-account-error-text");
    var confirmBtn = document.getElementById("delete-account-confirm-btn");
    var cancelBtn = document.getElementById("delete-account-cancel-btn");
    var closeBtn = document.getElementById("delete-account-close-btn");

    if (!openBtn || !modal || !form || !pwInput || !confirmBtn) return;

    var isDeleting = false;
    var origConfirmHtml = confirmBtn.innerHTML;

    function showError(msg) {
      if (errorText) errorText.textContent = msg;
      if (errorBox) errorBox.hidden = false;
      pwInput.setAttribute("aria-invalid", "true");
    }

    function clearError() {
      if (errorText) errorText.textContent = "";
      if (errorBox) errorBox.hidden = true;
      pwInput.removeAttribute("aria-invalid");
    }

    function setBusy(busy) {
      isDeleting = busy;
      confirmBtn.disabled = busy;
      if (cancelBtn) cancelBtn.disabled = busy;
      if (closeBtn) closeBtn.disabled = busy;
      pwInput.readOnly = busy;
      if (busy) {
        confirmBtn.innerHTML = '<span class="spinner" aria-hidden="true"></span> <span>Deleting Account...</span>';
      } else {
        confirmBtn.innerHTML = origConfirmHtml;
      }
    }

    function resetModal() {
      clearError();
      pwInput.value = "";
      pwInput.type = "password";
      if (pwToggle) pwToggle.setAttribute("aria-label", "Show password");
      setBusy(false);
    }

    function handleCloseModal() {
      if (isDeleting) return;
      if (window.PATHMATE && typeof window.PATHMATE.closeModal === "function") {
        window.PATHMATE.closeModal("delete-account-modal");
      } else {
        modal.classList.remove("is-open");
        modal.setAttribute("aria-hidden", "true");
        document.body.style.overflow = "";
      }
      resetModal();
      openBtn.focus();
    }

    openBtn.addEventListener("click", function () {
      resetModal();
      if (window.PATHMATE && typeof window.PATHMATE.openModal === "function") {
        window.PATHMATE.openModal("delete-account-modal");
      } else {
        modal.classList.add("is-open");
        modal.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";
      }
      window.requestAnimationFrame(function () {
        pwInput.focus();
      });
    });

    modal.addEventListener("click", function (e) {
      if (e.target === modal || e.target.closest("[data-modal-close]")) {
        e.stopPropagation();
        handleCloseModal();
      }
    }, true);

    document.addEventListener("keydown", function (e) {
      if (!document.body.contains(modal) || !modal.classList.contains("is-open")) return;
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        if (!isDeleting) {
          handleCloseModal();
        }
      }
    }, true);

    modal.addEventListener("keydown", function (e) {
      if (e.key === "Tab") {
        var focusables = Array.from(
          modal.querySelectorAll(
            'button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        ).filter(function (el) {
          return el.offsetParent !== null;
        });
        if (!focusables.length) return;
        var first = focusables[0];
        var last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    });

    pwInput.addEventListener("input", clearError);

    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      if (isDeleting) return;

      var password = pwInput.value || "";
      if (!password) {
        showError("Please enter your current password.");
        pwInput.focus();
        return;
      }

      clearError();
      setBusy(true);

      try {
        var deleteUrl = form.getAttribute("data-delete-url") || form.getAttribute("action");
        var res = await window.PATHMATE.apiFetch(deleteUrl, {
          method: "POST",
          body: JSON.stringify({ password: password }),
        });
        if (res && res.ok) {
          pwInput.value = "";
          window.location.assign((res && res.redirect_url) || "/login");
          return;
        }
        setBusy(false);
        showError((res && res.error) || "Unable to delete your account. Please try again.");
      } catch (err) {
        setBusy(false);
        showError((err && err.message) || "Incorrect password. Please try again.");
        pwInput.focus();
        pwInput.select();
      }
    });
  }

  function initSavedWorkspace() {
    var root = document.querySelector(".saved-workspace");
    if (!root || root.getAttribute("data-pm-bound") === "1") return;
    root.setAttribute("data-pm-bound", "1");

    var tabButtons = root.querySelectorAll("[data-saved-tab]");
    var sections = root.querySelectorAll("[data-saved-section]");
    var searchInput = document.getElementById("saved-search-input");
    var clearBtn = document.getElementById("saved-search-clear");
    var searchEmpty = document.getElementById("saved-search-empty");
    var activeTab = "all";

    tabButtons.forEach(function (btn) {
      if (btn.classList.contains("is-active")) {
        activeTab = btn.getAttribute("data-saved-tab") || "all";
      }
    });

    function applyFilter() {
      var q = searchInput ? (searchInput.value || "").trim().toLowerCase() : "";
      if (clearBtn) clearBtn.style.display = q ? "inline-flex" : "none";

      var totalVisibleCards = 0;
      sections.forEach(function (sec) {
        var group = sec.getAttribute("data-saved-section");
        var inTab = activeTab === "all" || activeTab === group;
        sec.classList.toggle("is-hidden", !inTab);
        if (!inTab) return;

        var cards = sec.querySelectorAll("[data-saved-card]");
        if (!cards.length) return;

        var groupVisible = 0;
        cards.forEach(function (card) {
          var hay = card.getAttribute("data-saved-search") || card.textContent.toLowerCase();
          var matched = !q || hay.indexOf(q) !== -1;
          card.style.display = matched ? "" : "none";
          if (matched) {
            groupVisible += 1;
            totalVisibleCards += 1;
          }
        });

        if (q && groupVisible === 0) {
          sec.classList.add("is-hidden");
        }
      });

      if (searchEmpty) {
        searchEmpty.style.display = q && totalVisibleCards === 0 ? "block" : "none";
      }
    }

    function setActiveTab(tab) {
      activeTab = tab || "all";
      tabButtons.forEach(function (btn) {
        var isMatch = btn.getAttribute("data-saved-tab") === activeTab;
        btn.classList.toggle("is-active", isMatch);
        btn.setAttribute("aria-selected", isMatch ? "true" : "false");
      });
      try {
        var nextUrl = new URL(window.location.href);
        if (activeTab === "all") nextUrl.searchParams.delete("tab");
        else nextUrl.searchParams.set("tab", activeTab);
        window.history.replaceState(window.history.state, "", nextUrl.pathname + nextUrl.search + nextUrl.hash);
      } catch (e) {}
      applyFilter();
    }

    tabButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        setActiveTab(btn.getAttribute("data-saved-tab") || "all");
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", applyFilter);
      searchInput.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && searchInput.value.trim()) {
          e.preventDefault();
          searchInput.value = "";
          applyFilter();
        }
      });
    }

    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        if (searchInput) {
          searchInput.value = "";
          searchInput.focus();
        }
        applyFilter();
      });
    }

    function refreshCounts() {
      var groups = ["colleges", "scholarships", "careers"];
      var total = 0;
      groups.forEach(function (g) {
        var count = root.querySelectorAll('[data-saved-card][data-saved-group="' + g + '"]').length;
        total += count;
        var span = root.querySelector('[data-saved-count="' + g + '"]');
        if (span) span.textContent = String(count);

        var sec = root.querySelector('[data-saved-section="' + g + '"]');
        if (sec && count === 0 && !sec.querySelector(".empty-state")) {
          var grid = sec.querySelector(".profile-saved-grid");
          if (grid) grid.remove();
          var meta = {
            colleges: {
              title: "No Saved Colleges",
              desc: "Bookmark colleges from Find College to compare fees, locations, and courses here.",
              href: "/colleges",
              cta: "Browse Colleges",
            },
            scholarships: {
              title: "No Saved Scholarships",
              desc: "Save matching schemes from Scholarship Finder to track required documents and deadlines.",
              href: "/scholarships",
              cta: "Explore Scholarships",
            },
            careers: {
              title: "No Saved Careers",
              desc: "Bookmark careers inside any Career Sector page to review roadmaps and salaries here.",
              href: "/explore",
              cta: "Explore Sectors",
            },
          }[g];
          var empty = document.createElement("div");
          empty.className = "empty-state";
          empty.innerHTML =
            "<h3>" + window.PATHMATE.escapeHtml(meta.title) + "</h3>" +
            "<p>" + window.PATHMATE.escapeHtml(meta.desc) + "</p>" +
            '<a href="' + meta.href + '" class="btn btn-primary btn-sm" style="margin-top:0.85rem;">' +
            window.PATHMATE.escapeHtml(meta.cta) + "</a>";
          sec.appendChild(empty);
        }
      });

      var allSpan = root.querySelector('[data-saved-count="all"]');
      if (allSpan) allSpan.textContent = String(total);
    }

    root.addEventListener("click", async function (e) {
      var btn = e.target.closest(".js-remove-saved");
      if (!btn || btn.disabled) return;
      var url = btn.getAttribute("data-remove-url");
      if (!url) return;

      btn.disabled = true;
      try {
        var res = await window.PATHMATE.apiFetch(url, { method: "DELETE" });
        if (!res.ok) {
          window.PATHMATE.showToast((res.data && res.data.error) || "Could not remove item.", "danger");
          btn.disabled = false;
          return;
        }
        var card = btn.closest("[data-saved-card]");
        if (card) {
          card.style.transition = "opacity 0.2s ease, transform 0.2s ease";
          card.style.opacity = "0";
          card.style.transform = "scale(0.96)";
          setTimeout(function () {
            card.remove();
            refreshCounts();
            applyFilter();
          }, 190);
        }
        window.PATHMATE.showToast("Removed from Saved Information.", "info");
      } catch (err) {
        window.PATHMATE.showToast("Network error removing saved item.", "danger");
        btn.disabled = false;
      }
    });

    applyFilter();
  }

  window.PATHMATE.registerPage(".settings-workspace", initAccountSettings);
  window.PATHMATE.registerPage(".saved-workspace", initSavedWorkspace);
})();
