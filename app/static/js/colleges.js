/* Find College JS: Deterministic Search, Pagination, Skeleton Loading, Modal, Bookmark Toggle */

window.PATHMATE.registerPage("#college-filter-form", function () {
  var form = document.getElementById("college-filter-form");
  if (!form || form.getAttribute("data-pm-init") === "1") return;
  form.setAttribute("data-pm-init", "1");

  var grid = document.getElementById("colleges-grid");
  var countEl = document.getElementById("college-count");
  var paginationEl = document.getElementById("colleges-pagination");
  var emptyEl = document.getElementById("colleges-empty");
  var emptyTextEl = document.getElementById("colleges-empty-text");
  var searchInput = document.getElementById("college-search-input");
  var searchClearBtn = document.getElementById("college-search-clear");
  var resetBtn = document.getElementById("cf-reset-btn");
  var modalSaveBtn = document.getElementById("college-modal-save-btn");
  var courseSelect = document.getElementById("cf-course");
  var stateSelect = document.getElementById("cf-state");
  var cityInput = document.getElementById("cf-city");
  var districtTrigger = document.getElementById("cf-city-trigger");
  var districtTriggerText = document.getElementById("cf-city-trigger-text");
  var districtModal = document.getElementById("district-modal");
  var districtStateNameEl = document.getElementById("district-modal-state-name");
  var districtSearchInput = document.getElementById("district-search-input");
  var districtSearchClear = document.getElementById("district-search-clear");
  var districtCountBadge = document.getElementById("district-count-badge");
  var districtGrid = document.getElementById("district-grid");
  var districtEmpty = document.getElementById("district-empty");
  var districtClearBtn = document.getElementById("district-clear-btn");
  var districtApplyBtn = document.getElementById("district-apply-btn");
  var activeCollege = null;
  var districtsDataCache = null;
  var pendingDistrict = "";
  var currentPage = Number((paginationEl && paginationEl.getAttribute("data-page")) || 1);
  var perPage = Number((paginationEl && paginationEl.getAttribute("data-per-page")) || 24);
  var searchTimer = null;
  var searchRequestSeq = 0;

  function renderPagination(meta) {
    if (!paginationEl) return;
    if (!meta || meta.total_pages <= 1) {
      paginationEl.innerHTML = "";
      return;
    }
    paginationEl.innerHTML =
      '<button type="button" class="btn btn-secondary btn-sm js-page-btn" data-page="' + (meta.page - 1) + '"' + (meta.has_prev ? "" : " disabled") + ">Previous</button>" +
      '<span class="pm-pagination-info">Page ' + meta.page + " of " + meta.total_pages + " (" + meta.total + " total)</span>" +
      '<button type="button" class="btn btn-secondary btn-sm js-page-btn" data-page="' + (meta.page + 1) + '"' + (meta.has_next ? "" : " disabled") + ">Next</button>";
  }

  function updateCountAndEmpty(visibleOrTotal, rawQuery) {
    if (countEl) countEl.textContent = String(visibleOrTotal);
    if (!emptyEl) return;
    if (visibleOrTotal > 0) {
      emptyEl.style.display = "none";
      return;
    }
    if (emptyTextEl) {
      emptyTextEl.textContent = rawQuery
        ? 'No colleges matched "' + rawQuery + '". Try another college name, city, state, or course.'
        : "No colleges matched your active filters. Try widening your budget or selecting another state.";
    }
    emptyEl.style.display = "block";
  }

  function deriveAcronym(name) {
    var stop = { of: 1, and: 1, for: 1, the: 1, in: 1, at: 1, on: 1, to: 1 };
    var words = String(name || "")
      .replace(/[(),.&-]/g, " ")
      .trim()
      .split(/\s+/);
    var letters = "";
    for (var i = 0; i < words.length; i += 1) {
      var w = words[i].toLowerCase();
      if (w && !stop[w]) letters += w.charAt(0);
    }
    return letters;
  }

  function buildCollegeSearchText(c) {
    return [
      c.name || "",
      deriveAcronym(c.name),
      c.city || "",
      c.state || "",
      c.location || "",
      c.college_type || "",
      (c.courses || []).join(" "),
    ]
      .join(" ")
      .toLowerCase();
  }

  if (grid) {
    grid.querySelectorAll("article.card").forEach(function (card) {
      var titleEl = card.querySelector(".card-title");
      var existing = card.getAttribute("data-college-search") || "";
      var acronym = deriveAcronym(titleEl ? titleEl.textContent : "");
      if (acronym && existing.indexOf(acronym) === -1) {
        card.setAttribute("data-college-search", existing + " " + acronym);
      }
    });
  }

  function badgeHtml(status) {
    var svg = window.PATHMATE.svgIcon;
    if (status === "verified_portal" || status === "portal_reference") {
      return '<span class="badge badge-success">' + svg("badge-check", 13) + " Official Portal Reference</span>";
    }
    if (status === "institutional_reference") {
      return '<span class="badge badge-accent">' + svg("badge-check", 13) + " Institutional Reference</span>";
    }
    if (status === "unverified") {
      return '<span class="badge">' + svg("info", 13) + " Unverified Record</span>";
    }
    return '<span class="badge">' + svg("info", 13) + " Reference Record</span>";
  }

  function isVerifiedStatus(status) {
    return status === "institutional_reference" || status === "portal_reference" || status === "verified_portal";
  }

  function renderColleges(colleges, paginationMeta) {
    var esc = window.PATHMATE.escapeHtml;
    var inr = window.PATHMATE.formatINR;
    var svg = window.PATHMATE.svgIcon;
    var rawQ = searchInput ? searchInput.value.trim() : "";

    if (!colleges.length) {
      grid.innerHTML = "";
      renderPagination(paginationMeta);
      updateCountAndEmpty(0, rawQ);
      return;
    }

    grid.innerHTML = colleges
      .map(function (c) {
        var coursesPreview = (c.courses || []).slice(0, 3).join(", ");
        var searchBlob = esc(buildCollegeSearchText(c));
        var dateLabel = isVerifiedStatus(c.verification_status)
          ? "Verified: " + esc(c.last_verified_at)
          : "Verification pending";
        return (
          '<article class="glass-panel glass-panel-interactive card" data-college-search="' + searchBlob + '">' +
          '<div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;">' +
          '<span class="rating-pill">' + svg("star", 14) + " " + Number(c.rating).toFixed(1) + "</span>" +
          '<button type="button" class="btn btn-ghost btn-sm btn-save js-save-college" data-college-id="' + c.id + '" data-save-url="/api/colleges/' + c.id + '/save" aria-pressed="' + (c.is_saved ? "true" : "false") + '" aria-label="' + (c.is_saved ? "Remove college from saved items" : "Save college") + '">' +
          svg(c.is_saved ? "bookmark-filled" : "bookmark", 16) +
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
          '<span style="font-size:0.78rem;color:var(--text-muted);">' + dateLabel + "</span>" +
          '<button type="button" class="btn btn-primary btn-sm js-open-college-modal" data-detail-url="/api/colleges/' + encodeURIComponent(c.slug) + '">View Details</button>' +
          "</div>" +
          "</article>"
        );
      })
      .join("");
    renderPagination(paginationMeta);
    var totalShown = paginationMeta && typeof paginationMeta.total === "number" ? paginationMeta.total : colleges.length;
    updateCountAndEmpty(totalShown, rawQ);
  }

  function toggleCollegeSave(collegeId, url) {
    return window.PATHMATE.toggleBookmark({
      url: url,
      buttonSelector: '.js-save-college[data-college-id="' + collegeId + '"]',
      itemLabel: "college",
      savedMessage: "College saved successfully",
    });
  }

  async function openCollegeDetail(detailUrl) {
    try {
      var data = await window.PATHMATE.apiFetch(detailUrl);
      var c = data.college;
      activeCollege = c;
      var esc = window.PATHMATE.escapeHtml;
      var inr = window.PATHMATE.formatINR;
      var modalStatusLabel = isVerifiedStatus(c.verification_status)
        ? "Verified: " + c.last_verified_at
        : "Unverified Record";

      document.getElementById("college-modal-type").textContent = c.college_type + " · Rating " + Number(c.rating).toFixed(1) + "/5";
      document.getElementById("college-modal-title").textContent = c.name;
      document.getElementById("college-modal-source").textContent = "Source: " + c.source + " · " + modalStatusLabel;
      document.getElementById("college-modal-website").href = window.PATHMATE.safeHttpUrl(c.official_website);
      window.PATHMATE.syncModalSaveButton(modalSaveBtn, Boolean(c.is_saved), "College");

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
        '<div class="modal-stat"><div class="modal-stat-label">Source Reference</div><div class="modal-stat-value"><a href="' + esc(window.PATHMATE.safeHttpUrl(c.source_url || c.official_website)) + '" target="_blank" rel="noopener noreferrer">' + esc(c.source) + "</a></div></div>" +
        "</div>" +
        '<div style="margin-bottom:1rem;"><strong>Admission Requirements:</strong><p style="margin:0.3rem 0 0;">' + esc(c.admission_requirements) + "</p></div>" +
        '<div><strong>Courses Offered:</strong><div style="display:flex;flex-wrap:wrap;gap:0.45rem;margin-top:0.45rem;">' + coursesHtml + "</div></div>";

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
      if (saved !== null) {
        window.PATHMATE.syncModalSaveButton(modalSaveBtn, saved, "College");
      }
    });
  }

  async function loadDistrictsData() {
    if (districtsDataCache) return districtsDataCache;
    if (!districtModal) return {};
    var url = districtModal.getAttribute("data-districts-url");
    if (!url) return {};
    districtsDataCache = await window.PATHMATE.apiFetch(url);
    return districtsDataCache;
  }

  function getDistrictsForState(data, stateName) {
    if (!data || !stateName) return [];
    if (Array.isArray(data[stateName])) return data[stateName];
    var lower = stateName.toLowerCase();
    var keys = Object.keys(data);
    for (var i = 0; i < keys.length; i += 1) {
      if (keys[i].toLowerCase() === lower) return data[keys[i]];
    }
    return [];
  }

  function findCompatibleDistrict(value, districts) {
    var trimmed = (value || "").trim().toLowerCase();
    if (!trimmed) return "";
    for (var i = 0; i < districts.length; i += 1) {
      if (districts[i].toLowerCase() === trimmed) return districts[i];
    }
    return "";
  }

  function syncDistrictTriggerState() {
    if (!districtTrigger || !stateSelect) return;
    var hasState = Boolean(stateSelect.value);
    if (!hasState && cityInput) {
      cityInput.value = "";
    }
    var selectedDistrict = cityInput ? (cityInput.value || "").trim() : "";

    districtTrigger.disabled = !hasState;
    if (!hasState) {
      districtTrigger.setAttribute("aria-disabled", "true");
      if (districtTriggerText) districtTriggerText.textContent = "Select state first";
      districtTrigger.classList.add("is-placeholder");
      districtTrigger.classList.remove("has-value");
      districtTrigger.setAttribute(
        "aria-label",
        "District: Select state first. Select a state before choosing a district."
      );
      return;
    }

    districtTrigger.removeAttribute("aria-disabled");
    if (districtTriggerText) {
      districtTriggerText.textContent = selectedDistrict || "Select district...";
    }
    districtTrigger.classList.toggle("is-placeholder", !selectedDistrict);
    districtTrigger.classList.toggle("has-value", Boolean(selectedDistrict));
    districtTrigger.setAttribute(
      "aria-label",
      "District: " + (selectedDistrict || "Select district...") + ". Press Enter or click to choose."
    );
  }

  function closeDistrictModalUI() {
    if (districtTrigger) {
      districtTrigger.setAttribute("aria-expanded", "false");
    }
    window.PATHMATE.closeModal("district-modal");
  }

  function updateDistrictSelectionUI() {
    if (!districtGrid) return;
    districtGrid.querySelectorAll(".district-option").forEach(function (opt) {
      var isSelected = opt.getAttribute("data-district") === pendingDistrict;
      opt.classList.toggle("is-selected", isSelected);
      opt.setAttribute("aria-selected", isSelected ? "true" : "false");
    });
  }

  function filterDistrictOptions() {
    if (!districtGrid || !districtSearchInput) return;
    var raw = districtSearchInput.value.trim();
    var q = raw.toLowerCase().replace(/\s+/g, " ");
    if (districtSearchClear) {
      districtSearchClear.style.display = raw.length ? "grid" : "none";
    }
    var visible = 0;
    districtGrid.querySelectorAll(".district-option").forEach(function (opt) {
      var name = (opt.getAttribute("data-district") || "").toLowerCase();
      var match = window.PATHMATE.matchesSearchQuery(name, q);
      opt.style.display = match ? "" : "none";
      if (match) visible += 1;
    });
    if (districtCountBadge) {
      districtCountBadge.textContent = visible + (visible === 1 ? " district" : " districts");
    }
    if (districtEmpty) {
      districtEmpty.style.display = visible === 0 ? "block" : "none";
    }
  }

  async function openDistrictModal(stateName) {
    if (!districtModal || !stateSelect || !stateSelect.value || !stateName) return;
    try {
      var data = await loadDistrictsData();
      var districts = getDistrictsForState(data, stateName);
      if (districtStateNameEl) districtStateNameEl.textContent = stateName;
      pendingDistrict = cityInput ? findCompatibleDistrict(cityInput.value, districts) : "";

      if (districtSearchInput) districtSearchInput.value = "";
      var esc = window.PATHMATE.escapeHtml;
      districtGrid.innerHTML = districts
        .map(function (d) {
          var selected = d === pendingDistrict;
          return (
            '<button type="button" role="option" class="district-option' +
            (selected ? " is-selected" : "") +
            '" data-district="' + esc(d) + '" aria-selected="' + (selected ? "true" : "false") + '">' +
            '<span class="district-option-name">' + esc(d) + "</span>" +
            '<span class="district-option-dot" aria-hidden="true"></span>' +
            "</button>"
          );
        })
        .join("");

      filterDistrictOptions();
      if (districtTrigger) districtTrigger.setAttribute("aria-expanded", "true");
      window.PATHMATE.openModal("district-modal");
      if (districtSearchInput) {
        setTimeout(function () {
          districtSearchInput.focus();
        }, 60);
      }
    } catch (err) {
      window.PATHMATE.showToast("Could not load district list for " + stateName + ".", "error");
    }
  }

  if (districtGrid) {
    districtGrid.addEventListener("click", function (e) {
      var opt = e.target.closest(".district-option");
      if (!opt) return;
      pendingDistrict = opt.getAttribute("data-district") || "";
      updateDistrictSelectionUI();
    });

    districtGrid.addEventListener("dblclick", function (e) {
      var opt = e.target.closest(".district-option");
      if (!opt) return;
      pendingDistrict = opt.getAttribute("data-district") || "";
      updateDistrictSelectionUI();
      if (cityInput) cityInput.value = pendingDistrict;
      syncDistrictTriggerState();
      closeDistrictModalUI();
      runSearch();
    });

    districtGrid.addEventListener("keydown", function (e) {
      var visible = Array.from(districtGrid.querySelectorAll(".district-option")).filter(function (el) {
        return el.style.display !== "none";
      });
      if (!visible.length) return;
      var idx = visible.indexOf(document.activeElement);
      if (idx === -1) return;
      var nextIdx = -1;
      if (e.key === "ArrowDown" || e.key === "ArrowRight") nextIdx = Math.min(visible.length - 1, idx + 1);
      else if (e.key === "ArrowUp" || e.key === "ArrowLeft") nextIdx = Math.max(0, idx - 1);
      else if (e.key === "Home") nextIdx = 0;
      else if (e.key === "End") nextIdx = visible.length - 1;
      if (nextIdx !== -1) {
        e.preventDefault();
        visible[nextIdx].focus();
      }
    });
  }

  if (districtSearchInput) {
    districtSearchInput.addEventListener("input", filterDistrictOptions);
    districtSearchInput.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && districtSearchInput.value.trim()) {
        e.stopPropagation();
        districtSearchInput.value = "";
        filterDistrictOptions();
      }
    });
  }

  if (districtSearchClear && districtSearchInput) {
    districtSearchClear.addEventListener("click", function () {
      districtSearchInput.value = "";
      filterDistrictOptions();
      districtSearchInput.focus();
    });
  }

  if (districtClearBtn) {
    districtClearBtn.addEventListener("click", function () {
      pendingDistrict = "";
      updateDistrictSelectionUI();
    });
  }

  if (districtApplyBtn) {
    districtApplyBtn.addEventListener("click", function () {
      if (cityInput) {
        cityInput.value = pendingDistrict;
      }
      syncDistrictTriggerState();
      closeDistrictModalUI();
      runSearch();
    });
  }

  if (districtModal) {
    districtModal.addEventListener("click", function (e) {
      if (e.target === districtModal || e.target.closest("[data-modal-close]")) {
        if (districtTrigger) districtTrigger.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && districtModal.classList.contains("is-open") && districtTrigger) {
        districtTrigger.setAttribute("aria-expanded", "false");
      }
    });
  }

  if (districtTrigger && stateSelect) {
    districtTrigger.addEventListener("click", function () {
      if (!stateSelect.value || districtTrigger.disabled) return;
      openDistrictModal(stateSelect.value);
    });
    districtTrigger.addEventListener("keydown", function (e) {
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && stateSelect.value && !districtTrigger.disabled) {
        e.preventDefault();
        openDistrictModal(stateSelect.value);
      }
    });
  }

  function syncSelectFromParam(selectEl, paramVal) {
    if (!selectEl || !paramVal) return;
    var target = paramVal.trim().toLowerCase();
    var matchOpt = Array.from(selectEl.options).find(function (opt) {
      return opt.value.toLowerCase() === target;
    });
    if (matchOpt) {
      selectEl.value = matchOpt.value;
      if (window.PATHMATE && window.PATHMATE.CustomSelectModal) {
        window.PATHMATE.CustomSelectModal.syncTrigger(selectEl);
      }
    }
  }

  var initParams = new URLSearchParams(window.location.search || "");
  if (courseSelect) {
    syncSelectFromParam(courseSelect, initParams.get("course") || "");
    courseSelect.addEventListener("change", function () {
      runSearch(1);
    });
  }

  if (stateSelect) {
    syncSelectFromParam(stateSelect, initParams.get("state") || "");
    syncDistrictTriggerState();

    stateSelect.addEventListener("change", async function () {
      var nextState = stateSelect.value;
      if (cityInput) cityInput.value = "";
      syncDistrictTriggerState();

      if (!nextState) {
        closeDistrictModalUI();
        runSearch(1);
        return;
      }

      await runSearch(1);
      openDistrictModal(nextState);
    });
  }

  async function runSearch(targetPage) {
    var formData = new FormData(form);
    var params = new URLSearchParams();
    var urlParams = new URLSearchParams();
    formData.forEach(function (val, key) {
      var trimmed = String(val).trim();
      if (trimmed) {
        params.append(key, trimmed);
        urlParams.append(key, trimmed);
      }
    });
    var qVal = searchInput ? searchInput.value.trim() : "";
    if (qVal) {
      params.set("q", qVal);
      urlParams.set("q", qVal);
    }
    currentPage = Math.max(1, targetPage || 1);
    params.set("page", String(currentPage));
    params.set("per_page", String(perPage));
    if (currentPage > 1) {
      urlParams.set("page", String(currentPage));
    }

    var nextQuery = urlParams.toString();
    var nextUrl = window.location.pathname + (nextQuery ? "?" + nextQuery : "");
    if (window.location.pathname + window.location.search !== nextUrl) {
      try {
        window.history.replaceState(window.history.state, "", nextUrl);
      } catch (e) {}
    }

    var seq = (searchRequestSeq += 1);
    if (emptyEl) emptyEl.style.display = "none";
    if (grid) {
      grid.innerHTML = window.PATHMATE.skeletonCardsHtml(6);
    }

    try {
      var res = await window.PATHMATE.apiFetch(
        form.getAttribute("data-search-url") + "?" + params.toString()
      );
      if (seq !== searchRequestSeq) return;
      renderColleges(res.colleges || [], res.pagination || null);
    } catch (err) {
      if (seq !== searchRequestSeq) return;
      if (grid) grid.innerHTML = "";
      window.PATHMATE.showToast(err.message || "College search failed.", "error");
    }
  }

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      var raw = searchInput.value.trim();
      if (searchClearBtn) searchClearBtn.style.display = raw.length ? "grid" : "none";
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(function () {
        runSearch(1);
      }, 200);
    });
    searchInput.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && searchInput.value.trim()) {
        e.preventDefault();
        searchInput.value = "";
        if (searchClearBtn) searchClearBtn.style.display = "none";
        runSearch(1);
      }
    });
  }

  if (searchClearBtn && searchInput) {
    searchClearBtn.addEventListener("click", function () {
      searchInput.value = "";
      searchClearBtn.style.display = "none";
      searchInput.focus();
      runSearch(1);
    });
  }

  if (paginationEl) {
    paginationEl.addEventListener("click", function (e) {
      var btn = e.target.closest(".js-page-btn");
      if (!btn || btn.disabled) return;
      var pageNum = Number(btn.getAttribute("data-page"));
      if (pageNum >= 1) {
        runSearch(pageNum);
        var toolbar = document.querySelector(".directory-toolbar");
        if (toolbar) toolbar.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
  }

  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      runSearch(1);
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      form.querySelectorAll("select").forEach(function (sel) {
        sel.value = "";
        if (window.PATHMATE && window.PATHMATE.CustomSelectModal) {
          window.PATHMATE.CustomSelectModal.syncTrigger(sel);
        }
      });
      if (cityInput) cityInput.value = "";
      if (searchInput) searchInput.value = "";
      if (searchClearBtn) searchClearBtn.style.display = "none";
      syncDistrictTriggerState();
      runSearch(1);
    });
  }

  var urlInitParams = new URLSearchParams(window.location.search || "");
  if (urlInitParams.get("open") === "district" && stateSelect) {
    if (stateSelect.value) {
      openDistrictModal(stateSelect.value);
    } else if (window.PATHMATE && window.PATHMATE.CustomSelectModal) {
      window.PATHMATE.CustomSelectModal.openForSelect(stateSelect);
    }
  }
});
