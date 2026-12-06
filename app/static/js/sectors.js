/* Sector Detail JS: Live Filter, Career Highlight from Dashboard, Details Modal, Bookmark Toggle */

document.addEventListener("DOMContentLoaded", function () {
  var searchInput = document.getElementById("career-search-input");
  var stressFilter = document.getElementById("career-stress-filter");
  var envFilter = document.getElementById("career-env-filter");
  var cards = Array.from(document.querySelectorAll(".career-card"));
  var countEl = document.getElementById("career-visible-count");
  var emptyEl = document.getElementById("careers-empty-filter");

  function applyFilter() {
    var q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    var stress = stressFilter ? stressFilter.value : "";
    var env = envFilter ? envFilter.value : "";
    var visible = 0;

    cards.forEach(function (card) {
      var title = card.getAttribute("data-career-title") || "";
      var skills = card.getAttribute("data-career-skills") || "";
      var cardStress = card.getAttribute("data-career-stress") || "";
      var cardEnv = card.getAttribute("data-career-env") || "";

      var matchQ = !q || title.indexOf(q) !== -1 || skills.indexOf(q) !== -1;
      var matchStress = !stress || cardStress === stress;
      var matchEnv = !env || cardEnv === env;
      var show = matchQ && matchStress && matchEnv;

      card.style.display = show ? "flex" : "none";
      if (show) visible += 1;
    });

    if (countEl) countEl.textContent = String(visible);
    if (emptyEl) emptyEl.style.display = visible === 0 ? "block" : "none";
  }

  if (searchInput) searchInput.addEventListener("input", applyFilter);
  if (stressFilter) stressFilter.addEventListener("change", applyFilter);
  if (envFilter) envFilter.addEventListener("change", applyFilter);

  // Auto-scroll and highlight when coming from Dashboard (?career=slug)
  var params = new URLSearchParams(window.location.search);
  var targetSlug = params.get("career");
  if (targetSlug) {
    var targetCard = document.getElementById("career-" + targetSlug);
    if (targetCard) {
      targetCard.classList.add("career-card--highlighted");
      setTimeout(function () {
        targetCard.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 160);
    }
  }

  function syncCardBookmarkButton(careerId, saved) {
    document.querySelectorAll('.js-save-career[data-career-id="' + careerId + '"]').forEach(function (btn) {
      btn.setAttribute("aria-pressed", saved ? "true" : "false");
      btn.innerHTML = window.PATHMATE.svgIcon(saved ? "bookmark-check" : "bookmark", 16) +
        "<span>" + (saved ? "Saved" : "Save") + "</span>";
    });
  }

  async function toggleCareerSave(careerId, url) {
    try {
      var res = await window.PATHMATE.apiFetch(url, { method: "POST" });
      syncCardBookmarkButton(careerId, Boolean(res.saved));
      window.PATHMATE.showToast(res.message || "Updated saved careers.", "success");
      return Boolean(res.saved);
    } catch (err) {
      window.PATHMATE.showToast(err.message || "Could not update bookmark.", "error");
      return null;
    }
  }

  document.querySelectorAll(".js-save-career").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var cid = btn.getAttribute("data-career-id");
      var url = btn.getAttribute("data-save-url");
      toggleCareerSave(cid, url);
    });
  });

  // Career Modal
  var modalSaveBtn = document.getElementById("career-modal-save-btn");
  var activeCareerForModal = null;

  if (modalSaveBtn) {
    modalSaveBtn.addEventListener("click", async function () {
      if (!activeCareerForModal) return;
      var saved = await toggleCareerSave(
        activeCareerForModal.id,
        "/api/careers/" + activeCareerForModal.id + "/save"
      );
      if (saved !== null) {
        modalSaveBtn.textContent = saved ? "Saved to Profile" : "Save Career";
      }
    });
  }

  document.querySelectorAll(".js-open-career-modal").forEach(function (btn) {
    btn.addEventListener("click", async function () {
      var detailUrl = btn.getAttribute("data-detail-url");
      try {
        var data = await window.PATHMATE.apiFetch(detailUrl);
        var c = data.career;
        activeCareerForModal = c;
        var esc = window.PATHMATE.escapeHtml;
        var lpa = window.PATHMATE.formatLPA;

        document.getElementById("career-modal-sector").textContent = c.sector_name + " · PATHMATE Estimate";
        document.getElementById("career-modal-title").textContent = c.title;
        document.getElementById("career-modal-provenance").textContent =
          "Source: " + c.source + " · Updated: " + c.last_verified_at;
        if (modalSaveBtn) {
          modalSaveBtn.textContent = c.is_saved ? "Saved to Profile" : "Save Career";
        }

        var skillsBadges = (c.skills || [])
          .map(function (s) { return '<span class="badge badge-accent">' + esc(s) + "</span>"; })
          .join("");
        var certBadges = (c.certifications || [])
          .map(function (cert) { return '<span class="badge">' + esc(cert) + "</span>"; })
          .join("");
        var roadmapHtml = (c.roadmap || [])
          .map(function (step, idx) {
            return (
              '<li class="roadmap-item">' +
              '<span class="roadmap-step-num">' + (idx + 1) + "</span>" +
              "<span>" + esc(step) + "</span>" +
              "</li>"
            );
          })
          .join("");

        document.getElementById("career-modal-body").innerHTML =
          '<p style="color:var(--text-primary);">' + esc(c.description) + "</p>" +
          '<div class="modal-stat-grid">' +
          '<div class="modal-stat"><div class="modal-stat-label">Entry Salary (India Estimate)</div><div class="modal-stat-value">' + lpa(c.entry_salary_min) + " – " + lpa(c.entry_salary_max) + "</div></div>" +
          '<div class="modal-stat"><div class="modal-stat-label">Mid-Level Salary (India Estimate)</div><div class="modal-stat-value">' + lpa(c.mid_salary_min) + " – " + lpa(c.mid_salary_max) + "</div></div>" +
          '<div class="modal-stat"><div class="modal-stat-label">Estimated Stress &amp; Timings</div><div class="modal-stat-value">' + esc(c.stress_level) + " · " + esc(c.work_timings) + "</div></div>" +
          '<div class="modal-stat"><div class="modal-stat-label">Environment</div><div class="modal-stat-value">' + esc(c.work_environment) + "</div></div>" +
          '<div class="modal-stat"><div class="modal-stat-label">Estimated Future Demand</div><div class="modal-stat-value">' + esc(c.future_demand_rating) + " / 5.0</div></div>" +
          '<div class="modal-stat"><div class="modal-stat-label">Estimated Automation Exposure &amp; Rating</div><div class="modal-stat-value">Auto: ' + esc(c.automation_exposure_rating) + "/5 · Rating " + esc(c.overall_rating) + "/5</div></div>" +
          "</div>" +
          '<div style="margin-bottom:1rem;"><strong>Educational Requirements:</strong><p style="margin:0.3rem 0 0;">' + esc(c.education_requirements) + "</p></div>" +
          '<div style="margin-bottom:1rem;"><strong>Required Skills:</strong><div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-top:0.45rem;">' + skillsBadges + "</div></div>" +
          '<div style="margin-bottom:1rem;"><strong>Recommended Certifications:</strong><div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-top:0.45rem;">' + (certBadges || '<span class="badge">Role dependent</span>') + "</div></div>" +
          '<div style="margin-bottom:1rem;"><strong>Career Roadmap:</strong><ol class="roadmap-list" style="margin-top:0.5rem;">' + roadmapHtml + "</ol></div>" +
          '<div class="disclaimer-box"><div><strong>Note:</strong> Salaries, stress levels, timings, and ratings are PATHMATE estimates and are not guaranteed.</div></div>';

        window.PATHMATE.openModal("career-modal");
      } catch (err) {
        window.PATHMATE.showToast(err.message || "Could not load career details.", "error");
      }
    });
  });
});
