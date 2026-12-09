/* Scholarship Finder JS: Deterministic Eligibility Matching, Pagination, Skeletons, Modal, Bookmark Toggle */

window.PATHMATE.registerPage("#scholarship-form", function () {
  var form = document.getElementById("scholarship-form");
  if (!form || form.getAttribute("data-pm-init") === "1") return;
  form.setAttribute("data-pm-init", "1");

  var grid = document.getElementById("scholarships-grid");
  var countEl = document.getElementById("scholarship-count");
  var paginationEl = document.getElementById("scholarships-pagination");
  var emptyEl = document.getElementById("scholarships-empty");
  var emptyTitleEl = document.getElementById("scholarships-empty-title");
  var emptyTextEl = document.getElementById("scholarships-empty-text");
  var searchInput = document.getElementById("scholarship-search-input");
  var searchClearBtn = document.getElementById("scholarship-search-clear");
  var showAllBtn = document.getElementById("sf-show-all-btn");
  var modalSaveBtn = document.getElementById("scholarship-modal-save-btn");
  var activeScholarship = null;
  var isMatchedMode = false;
  var perPage = Number((paginationEl && paginationEl.getAttribute("data-per-page")) || 24);
  var searchTimer = null;
  var browseSeq = 0;

  var directorySearch = window.PATHMATE.bindDirectorySearch({
    input: searchInput,
    clearBtn: searchClearBtn,
    grid: grid,
    countEl: countEl,
    searchAttr: "data-scholarship-search",
    onUpdate: function (state) {
      if (!emptyEl) return;
      if (!isMatchedMode) return;
      if (state.visibleCount > 0) {
        emptyEl.style.display = "none";
        return;
      }
      if (state.totalCards === 0) {
        if (emptyTitleEl) emptyTitleEl.textContent = "No Potential Matches Found";
        if (emptyTextEl) {
          emptyTextEl.textContent =
            "No schemes matched your exact combination of criteria. Click Show All Schemes to browse every listed portal reference.";
        }
      } else {
        if (emptyTitleEl) emptyTitleEl.textContent = "No scholarships found";
        if (emptyTextEl) {
          emptyTextEl.textContent = state.rawQuery
            ? 'No scholarships matched "' + state.rawQuery + '". Try another scholarship name, provider, category, or eligibility keyword.'
            : "No scholarships available.";
        }
      }
      emptyEl.style.display = "block";
    },
  });

  function renderPagination(meta) {
    if (!paginationEl) return;
    if (isMatchedMode || !meta || meta.total_pages <= 1) {
      paginationEl.innerHTML = "";
      return;
    }
    paginationEl.innerHTML =
      '<button type="button" class="btn btn-secondary btn-sm js-sch-page-btn" data-page="' + (meta.page - 1) + '"' + (meta.has_prev ? "" : " disabled") + ">Previous</button>" +
      '<span class="pm-pagination-info">Page ' + meta.page + " of " + meta.total_pages + " (" + meta.total + " total)</span>" +
      '<button type="button" class="btn btn-secondary btn-sm js-sch-page-btn" data-page="' + (meta.page + 1) + '"' + (meta.has_next ? "" : " disabled") + ">Next</button>";
  }

  function buildScholarshipSearchText(s) {
    var elig = s.eligibility || {};
    var parts = [
      s.name || "",
      s.provider || "",
      s.description || "",
      s.award_summary || "",
      s.deadline || "",
      (s.education_levels || []).join(" "),
      (s.courses || []).join(" "),
      (elig.categories || []).join(" "),
      (elig.states || []).join(" "),
      (elig.college_types || []).join(" "),
      (elig.assistance_types || []).join(" "),
      elig.gender || "",
      s.application_frequency || elig.application_frequency || "",
      elig.disability_required ? "pwd disability differently abled" : "",
      elig.min_percentage !== null && elig.min_percentage !== undefined
        ? "min " + elig.min_percentage + "% percentage merit"
        : "",
      s.family_income_limit ? "income limit " + s.family_income_limit : "",
      (s.matched_reasons || []).join(" "),
      (s.missing_info || []).join(" "),
    ];
    return parts.join(" ").toLowerCase();
  }

  function statusBadge(status) {
    var svg = window.PATHMATE.svgIcon;
    if (status === "portal_reference" || status === "verified_portal") {
      return '<span class="badge badge-success">' + svg("badge-check", 13) + " Official Portal Reference</span>";
    }
    return '<span class="badge badge-accent">' + svg("info", 13) + " Reference Record</span>";
  }

  function renderScholarships(items, matchedMode, paginationMeta) {
    var esc = window.PATHMATE.escapeHtml;
    var svg = window.PATHMATE.svgIcon;
    isMatchedMode = Boolean(matchedMode);
    var rawQ = searchInput ? searchInput.value.trim() : "";

    if (!items.length) {
      grid.innerHTML = "";
      renderPagination(paginationMeta);
      if (isMatchedMode) {
        directorySearch.filter();
      } else {
        if (countEl) countEl.textContent = "0";
        if (emptyEl) {
          if (emptyTitleEl) emptyTitleEl.textContent = "No scholarships found";
          if (emptyTextEl) {
            emptyTextEl.textContent = rawQ
              ? 'No scholarships matched "' + rawQ + '". Try another scholarship name, provider, or keyword.'
              : "No scholarships available.";
          }
          emptyEl.style.display = "block";
        }
      }
      return;
    }

    grid.innerHTML = items
      .map(function (s) {
        var matchInfo = "";
        if (matchedMode) {
          var reasonsHtml = (s.matched_reasons || [])
            .map(function (r) { return "<li>" + esc(r) + "</li>"; })
            .join("");
          var missingHtml = (s.missing_info || []).length
            ? '<div style="margin-top:0.5rem;font-size:0.84rem;color:var(--text-secondary);"><strong>Missing / Unconfirmed:</strong> ' +
              esc(s.missing_info.join("; ")) + "</div>"
            : "";
          matchInfo =
            '<div style="padding:0.75rem;border-radius:var(--radius-sm);background:var(--bg-subtle);border:1px solid var(--border-subtle);">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">' +
            '<span class="badge badge-accent">' + esc(s.eligibility_status) + "</span>" +
            '<strong style="font-size:0.86rem;color:var(--accent-success);">' + esc(s.match_score) + "% Match</strong>" +
            "</div>" +
            '<ul style="margin:0;padding-left:1.1rem;font-size:0.84rem;color:var(--text-secondary);">' + reasonsHtml + "</ul>" +
            missingHtml +
            "</div>";
        }

        var searchBlob = esc(buildScholarshipSearchText(s));
        return (
          '<article class="glass-panel glass-panel-interactive card" data-scholarship-search="' + searchBlob + '">' +
          '<div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;">' +
          statusBadge(s.verification_status) +
          '<button type="button" class="btn btn-ghost btn-sm btn-save js-save-scholarship" data-scholarship-id="' + s.id + '" data-save-url="/api/scholarships/' + s.id + '/save" aria-pressed="' + (s.is_saved ? "true" : "false") + '" aria-label="' + (s.is_saved ? "Remove scholarship from saved items" : "Save scholarship") + '">' +
          svg(s.is_saved ? "bookmark-filled" : "bookmark", 16) +
          "<span>" + (s.is_saved ? "Saved" : "Save") + "</span></button>" +
          "</div>" +
          '<h3 class="card-title">' + esc(s.name) + "</h3>" +
          '<p style="font-size:0.86rem;color:var(--text-muted);margin:0;">Provider: ' + esc(s.provider) + "</p>" +
          '<p class="card-desc">' + esc(s.description) + "</p>" +
          matchInfo +
          '<div class="card-meta">' +
          '<span class="badge badge-accent">Award: ' + esc(s.award_summary) + "</span>" +
          '<span class="badge">Frequency: ' + esc(s.application_frequency || "Annual") + "</span>" +
          '<span class="badge">Deadline: ' + esc(s.deadline) + "</span>" +
          "</div>" +
          '<div class="card-actions">' +
          '<a href="' + esc(window.PATHMATE.safeHttpUrl(s.official_application_url)) + '" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm">Official Portal ' + svg("external-link", 14) + "</a>" +
          '<button type="button" class="btn btn-primary btn-sm js-open-scholarship-modal" data-detail-url="/api/scholarships/' + encodeURIComponent(s.slug) + '">View Details</button>' +
          "</div>" +
          "</article>"
        );
      })
      .join("");
    renderPagination(paginationMeta);
    if (isMatchedMode) {
      directorySearch.filter();
    } else {
      if (emptyEl) emptyEl.style.display = "none";
      if (countEl) {
        countEl.textContent = String(
          paginationMeta && typeof paginationMeta.total === "number" ? paginationMeta.total : items.length
        );
      }
    }
  }

  function toggleScholarshipSave(id, url) {
    return window.PATHMATE.toggleBookmark({
      url: url,
      buttonSelector: '.js-save-scholarship[data-scholarship-id="' + id + '"]',
      itemLabel: "scholarship",
      savedMessage: "Scholarship saved successfully",
    });
  }

  async function openScholarshipModal(detailUrl) {
    try {
      var data = await window.PATHMATE.apiFetch(detailUrl);
      var s = data.scholarship;
      activeScholarship = s;
      var esc = window.PATHMATE.escapeHtml;

      document.getElementById("scholarship-modal-provider").textContent = s.provider;
      document.getElementById("scholarship-modal-title").textContent = s.name;
      document.getElementById("scholarship-modal-source").textContent = "Source: " + s.source + " · Verified: " + s.last_verified_at;
      document.getElementById("scholarship-modal-portal").href = window.PATHMATE.safeHttpUrl(s.official_application_url);
      window.PATHMATE.syncModalSaveButton(modalSaveBtn, Boolean(s.is_saved), "Scholarship");

      var docsHtml = (s.required_documents || [])
        .map(function (doc) { return "<li>" + esc(doc) + "</li>"; })
        .join("");

      document.getElementById("scholarship-modal-body").innerHTML =
        '<p style="color:var(--text-primary);">' + esc(s.description) + "</p>" +
        '<div class="modal-stat-grid">' +
        '<div class="modal-stat"><div class="modal-stat-label">Award Details</div><div class="modal-stat-value">' + esc(s.award_summary) + "</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">Frequency &amp; Deadline</div><div class="modal-stat-value">' + esc(s.application_frequency || "Annual") + " · " + esc(s.deadline) + "</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">Education Levels</div><div class="modal-stat-value">' + esc((s.education_levels || []).join(", ")) + "</div></div>" +
        '<div class="modal-stat"><div class="modal-stat-label">Income Ceiling</div><div class="modal-stat-value">' + (s.family_income_limit ? window.PATHMATE.formatINR(s.family_income_limit) + "/yr" : "See official guidelines") + "</div></div>" +
        "</div>" +
        '<div><strong>Required Documents (Typical):</strong><ul style="margin:0.4rem 0 0;padding-left:1.2rem;color:var(--text-secondary);">' + docsHtml + "</ul></div>";

      window.PATHMATE.openModal("scholarship-modal");
    } catch (err) {
      window.PATHMATE.showToast(err.message || "Could not load scholarship details.", "error");
    }
  }

  grid.addEventListener("click", function (e) {
    var saveBtn = e.target.closest(".js-save-scholarship");
    if (saveBtn) {
      toggleScholarshipSave(saveBtn.getAttribute("data-scholarship-id"), saveBtn.getAttribute("data-save-url"));
      return;
    }
    var detailBtn = e.target.closest(".js-open-scholarship-modal");
    if (detailBtn) {
      openScholarshipModal(detailBtn.getAttribute("data-detail-url"));
    }
  });

  if (modalSaveBtn) {
    modalSaveBtn.addEventListener("click", async function () {
      if (!activeScholarship) return;
      var saved = await toggleScholarshipSave(activeScholarship.id, "/api/scholarships/" + activeScholarship.id + "/save");
      if (saved !== null) {
        window.PATHMATE.syncModalSaveButton(modalSaveBtn, saved, "Scholarship");
      }
    });
  }

  async function loadBrowseScholarships(pageNum) {
    var seq = (browseSeq += 1);
    var q = searchInput ? searchInput.value.trim() : "";
    var params = new URLSearchParams();
    if (q) params.set("q", q);
    params.set("page", String(Math.max(1, pageNum || 1)));
    params.set("per_page", String(perPage));

    if (emptyEl) emptyEl.style.display = "none";
    if (grid) grid.innerHTML = window.PATHMATE.skeletonCardsHtml(4);
    try {
      var res = await window.PATHMATE.apiFetch("/api/scholarships/all?" + params.toString());
      if (seq !== browseSeq) return;
      renderScholarships(res.scholarships || [], false, res.pagination || null);
    } catch (err) {
      if (seq !== browseSeq) return;
      if (grid) grid.innerHTML = "";
      window.PATHMATE.showToast(err.message || "Could not fetch scholarships.", "error");
    }
  }

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      var raw = searchInput.value.trim();
      if (searchClearBtn) searchClearBtn.style.display = raw.length ? "grid" : "none";
      if (isMatchedMode) return;
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(function () {
        loadBrowseScholarships(1);
      }, 200);
    });
    searchInput.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && searchInput.value.trim() && !isMatchedMode) {
        e.preventDefault();
        searchInput.value = "";
        if (searchClearBtn) searchClearBtn.style.display = "none";
        loadBrowseScholarships(1);
      }
    });
  }

  if (searchClearBtn && searchInput) {
    searchClearBtn.addEventListener("click", function () {
      if (isMatchedMode) return;
      searchInput.value = "";
      searchClearBtn.style.display = "none";
      searchInput.focus();
      loadBrowseScholarships(1);
    });
  }

  if (paginationEl) {
    paginationEl.addEventListener("click", function (e) {
      var btn = e.target.closest(".js-sch-page-btn");
      if (!btn || btn.disabled) return;
      var pageNum = Number(btn.getAttribute("data-page"));
      if (pageNum >= 1) {
        loadBrowseScholarships(pageNum);
        var toolbar = document.querySelector(".directory-toolbar");
        if (toolbar) toolbar.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
  }

  if (form) {
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      var assistance = Array.from(form.querySelectorAll('input[name="assistance_types"]:checked')).map(function (el) {
        return el.value;
      });
      var payload = {
        education_level: document.getElementById("sf-level").value,
        current_course: document.getElementById("sf-course").value,
        year_of_study: document.getElementById("sf-year").value,
        state: document.getElementById("sf-state").value,
        college_type: document.getElementById("sf-college-type").value,
        percentage: document.getElementById("sf-percentage").value,
        academic_year: document.getElementById("sf-academic-year").value,
        income_range: document.getElementById("sf-income").value,
        assistance_types: assistance,
        category: document.getElementById("sf-category").value,
        gender: document.getElementById("sf-gender").value,
        has_disability: document.getElementById("sf-disability").checked,
      };
      if (grid) grid.innerHTML = window.PATHMATE.skeletonCardsHtml(4);
      if (paginationEl) paginationEl.innerHTML = "";
      try {
        var res = await window.PATHMATE.apiFetch(form.getAttribute("data-match-url"), {
          method: "POST",
          body: JSON.stringify(payload),
        });
        renderScholarships(res.scholarships || [], true, null);
        window.PATHMATE.showToast("Scholarship eligibility evaluation complete.", "success");
      } catch (err) {
        if (grid) grid.innerHTML = "";
        window.PATHMATE.showToast(err.message || "Could not evaluate scholarships.", "error");
      }
    });
  }

  if (showAllBtn) {
    showAllBtn.addEventListener("click", function () {
      if (searchInput) searchInput.value = "";
      if (searchClearBtn) searchClearBtn.style.display = "none";
      loadBrowseScholarships(1);
    });
  }
});
