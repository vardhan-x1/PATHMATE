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
