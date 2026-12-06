/* Find College JS: Deterministic Search, Modal, Bookmark Toggle */

document.addEventListener("DOMContentLoaded", function () {
  var form = document.getElementById("college-filter-form");
  var grid = document.getElementById("colleges-grid");
  var countEl = document.getElementById("college-count");
  var emptyEl = document.getElementById("colleges-empty");
  var resetBtn = document.getElementById("cf-reset-btn");
  var modalSaveBtn = document.getElementById("college-modal-save-btn");
  var activeCollege = null;

  function badgeHtml(status) {
    var svg = window.PATHMATE.svgIcon;
    if (status === "institutional_reference") {
      return '<span class="badge badge-accent">' + svg("badge-check", 13) + " Institutional Reference</span>";
    }
    return '<span class="badge badge-warning">' + svg("info", 13) + " Sample / Unverified Data</span>";
  }

  function renderColleges(colleges) {
    var esc = window.PATHMATE.escapeHtml;
    var inr = window.PATHMATE.formatINR;
    var svg = window.PATHMATE.svgIcon;

    if (countEl) countEl.textContent = String(colleges.length);
    if (!colleges.length) {
      grid.innerHTML = "";
      emptyEl.style.display = "block";
      return;
    }
    emptyEl.style.display = "none";

    grid.innerHTML = colleges
      .map(function (c) {
        var coursesPreview = (c.courses || []).slice(0, 3).join(", ");
        return (
          '<article class="glass-panel glass-panel-interactive card">' +
          '<div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;">' +
          '<span class="rating-pill">' + svg("star", 14) + " " + Number(c.rating).toFixed(1) + "</span>" +
          '<button type="button" class="btn btn-ghost btn-sm js-save-college" data-college-id="' + c.id + '" data-save-url="/api/colleges/' + c.id + '/save" aria-pressed="' + (c.is_saved ? "true" : "false") + '">' +
          svg(c.is_saved ? "bookmark-check" : "bookmark", 16) +
          "<span>" + (c.is_saved ? "Saved" : "Save") + "</span></button>" +
          "</div>" +
          '<h3 class="card-title">' + esc(c.name) + "</h3>" +
          '<p style="font-size:0.86rem;color:var(--text-muted);margin:0;display:flex;align-items:center;gap:0.35rem;">' + svg("map-pin", 14) + " " + esc(c.location) + " · " + esc(c.college_type) + "</p>" +
          '<p class="card-desc" style="font-size:0.88rem;"><strong>Courses:</strong> ' + esc(coursesPreview) + "</p>" +
          '<div class="card-meta">' +
          '<span class="badge">Approx Fee: ' + inr(c.annual_fee_min) + " – " + inr(c.annual_fee_max) + "/yr</span>" +
          badgeHtml(c.verification_status) +
          "</div>" +
          '<div class="card-actions">' +
          '<span style="font-size:0.78rem;color:var(--text-muted);">Verified: ' + esc(c.last_verified_at) + "</span>" +
          '<button type="button" class="btn btn-primary btn-sm js-open-college-modal" data-detail-url="/api/colleges/' + encodeURIComponent(c.slug) + '">View Details</button>' +
          "</div>" +
          "</article>"
        );
      })
      .join("");
  }

  async function toggleCollegeSave(collegeId, url) {
    try {
      var res = await window.PATHMATE.apiFetch(url, { method: "POST" });
      document.querySelectorAll('.js-save-college[data-college-id="' + collegeId + '"]').forEach(function (btn) {
        btn.setAttribute("aria-pressed", res.saved ? "true" : "false");
        btn.innerHTML = window.PATHMATE.svgIcon(res.saved ? "bookmark-check" : "bookmark", 16) +
          "<span>" + (res.saved ? "Saved" : "Save") + "</span>";
      });
      window.PATHMATE.showToast(res.message || "Updated saved colleges.", "success");
      return Boolean(res.saved);
    } catch (err) {
      window.PATHMATE.showToast(err.message || "Could not update saved college.", "error");
      return null;
    }
  }

  async function openCollegeDetail(detailUrl) {
    try {
      var data = await window.PATHMATE.apiFetch(detailUrl);
      var c = data.college;
      activeCollege = c;
      var esc = window.PATHMATE.escapeHtml;
      var inr = window.PATHMATE.formatINR;

      document.getElementById("college-modal-type").textContent = c.college_type + " · Rating " + Number(c.rating).toFixed(1) + "/5";
      document.getElementById("college-modal-title").textContent = c.name;
      document.getElementById("college-modal-source").textContent = "Source: " + c.source + " · Verified: " + c.last_verified_at;
      document.getElementById("college-modal-website").href = c.official_website;
      if (modalSaveBtn) modalSaveBtn.textContent = c.is_saved ? "Saved to Profile" : "Save College";

      var coursesHtml = (c.courses || [])
        .map(function (course) { return '<span class="badge badge-accent">' + esc(course) + "</span>"; })
        .join("");

      document.getElementById("college-modal-body").innerHTML =
        '<p style="color:var(--text-primary);">' + esc(c.description) + "</p>" +
        '<div class="modal-stat-grid">' +
        '<div class="modal-stat"><div class="modal-stat-label">Location</div><div class="modal-stat-value">' + esc(c.location) + "</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">Education Levels</div><div class="modal-stat-value">' + esc((c.education_levels || []).join(", ")) + "</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">Approximate Annual Fee</div><div class="modal-stat-value">' + inr(c.annual_fee_min) + " – " + inr(c.annual_fee_max) + "</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">PATHMATE Rating</div><div class="modal-stat-value">' + Number(c.rating).toFixed(1) + " / 5.0</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">Verification Status</div><div class="modal-stat-value">' + badgeHtml(c.verification_status) + "</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">Source Reference</div><div class="modal-stat-value"><a href="' + esc(c.source_url || c.official_website) + '" target="_blank" rel="noopener noreferrer">' + esc(c.source) + "</a></div></div>" +
        "</div>" +
        '<div style="margin-bottom:1rem;"><strong>Admission Requirements:</strong><p style="margin:0.3rem 0 0;">' + esc(c.admission_requirements) + "</p></div>" +
        '<div style="margin-bottom:1rem;"><strong>Courses Offered:</strong><div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-top:0.45rem;">' + coursesHtml + "</div></div>" +
        '<div class="disclaimer-box"><div><strong>Note:</strong> Fees, admission rules, and ratings are approximate reference figures. Verify directly on the official website.</div></div>';

      window.PATHMATE.openModal("college-modal");
    } catch (err) {
      window.PATHMATE.showToast(err.message || "Could not load college details.", "error");
    }
  }

  grid.addEventListener("click", function (e) {
    var saveBtn = e.target.closest(".js-save-college");
    if (saveBtn) {
      toggleCollegeSave(saveBtn.getAttribute("data-college-id"), saveBtn.getAttribute("data-save-url"));
      return;
    }
    var detailBtn = e.target.closest(".js-open-college-modal");
    if (detailBtn) {
      openCollegeDetail(detailBtn.getAttribute("data-detail-url"));
    }
  });

  if (modalSaveBtn) {
    modalSaveBtn.addEventListener("click", async function () {
      if (!activeCollege) return;
      var saved = await toggleCollegeSave(activeCollege.id, "/api/colleges/" + activeCollege.id + "/save");
      if (saved !== null) modalSaveBtn.textContent = saved ? "Saved to Profile" : "Save College";
    });
  }

  async function runSearch() {
    var formData = new FormData(form);
    var params = new URLSearchParams();
    formData.forEach(function (val, key) {
      if (String(val).trim()) params.append(key, String(val).trim());
    });
    try {
      var res = await window.PATHMATE.apiFetch(
        form.getAttribute("data-search-url") + "?" + params.toString()
      );
      renderColleges(res.colleges || []);
    } catch (err) {
      window.PATHMATE.showToast(err.message || "College search failed.", "error");
    }
  }

  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      runSearch();
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      form.reset();
      runSearch();
    });
  }
});
