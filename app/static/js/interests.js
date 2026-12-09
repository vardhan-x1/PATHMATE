/* Multi-Step Interest Questionnaire & Deterministic Results Rendering */

window.PATHMATE.registerPage("#interest-form", function () {
  var form = document.getElementById("interest-form");
  if (!form || form.getAttribute("data-pm-init") === "1") return;
  form.setAttribute("data-pm-init", "1");

  var currentStep = 1;
  var totalSteps = 4;
  var prevBtn = document.getElementById("iq-prev-btn");
  var nextBtn = document.getElementById("iq-next-btn");
  var submitBtn = document.getElementById("iq-submit-btn");
  var resultsSection = document.getElementById("interest-results-section");
  var resultsList = document.getElementById("interest-results-list");

  function renderStep() {
    document.querySelectorAll("[data-step-pane]").forEach(function (pane) {
      var stepNum = Number(pane.getAttribute("data-step-pane"));
      pane.classList.toggle("is-active", stepNum === currentStep);
    });

    document.querySelectorAll("[data-step-indicator]").forEach(function (ind) {
      var stepNum = Number(ind.getAttribute("data-step-indicator"));
      ind.classList.toggle("is-active", stepNum === currentStep);
      ind.classList.toggle("is-done", stepNum < currentStep);
    });

    prevBtn.disabled = currentStep === 1;
    nextBtn.style.display = currentStep < totalSteps ? "inline-flex" : "none";
    submitBtn.style.display = currentStep === totalSteps ? "inline-flex" : "none";
  }

  function validateCurrentStep() {
    if (currentStep === 1) {
      var lvl = (document.getElementById("iq-education-level").value || "").trim();
      var qual = (document.getElementById("iq-qualification").value || "").trim();
      if (!lvl) {
        window.PATHMATE.showToast("Please select your current education level.", "error");
        return false;
      }
      if (!qual) {
        window.PATHMATE.showToast("Please enter your current qualification or stream.", "error");
        return false;
      }
    } else if (currentStep === 2) {
      if (!form.querySelectorAll('input[name="interests"]:checked').length) {
        window.PATHMATE.showToast("Please select at least one interest.", "error");
        return false;
      }
    } else if (currentStep === 3) {
      if (!form.querySelectorAll('input[name="work_hours"]:checked').length) {
        window.PATHMATE.showToast("Please select preferred working hours.", "error");
        return false;
      }
      if (!form.querySelector('input[name="stress_tolerance"]:checked')) {
        window.PATHMATE.showToast("Please select your stress tolerance level.", "error");
        return false;
      }
      if (!form.querySelectorAll('input[name="work_environments"]:checked').length) {
        window.PATHMATE.showToast("Please select at least one work environment.", "error");
        return false;
      }
    }
    return true;
  }

  prevBtn.addEventListener("click", function () {
    if (currentStep > 1) {
      currentStep -= 1;
      renderStep();
    }
  });

  nextBtn.addEventListener("click", function () {
    if (validateCurrentStep() && currentStep < totalSteps) {
      currentStep += 1;
      renderStep();
    }
  });

  function collectChecked(name) {
    return Array.from(form.querySelectorAll('input[name="' + name + '"]:checked')).map(function (el) {
      return el.value;
    });
  }

  function renderResults(results) {
    var esc = window.PATHMATE.escapeHtml;
    resultsList.innerHTML = results
      .map(function (r) {
        var reasonsHtml = (r.reasons || [])
          .map(function (reason) {
            return "<li>" + esc(reason) + "</li>";
          })
          .join("");
        return (
          '<article class="glass-panel glass-panel-interactive card">' +
          '<div style="display:flex;align-items:flex-start;justify-content:space-between;gap:0.75rem;">' +
          '<h3 class="card-title">' + esc(r.sector_name) + "</h3>" +
          '<span class="badge badge-accent" style="flex-shrink:0;white-space:nowrap;">' + esc(r.score) + "% Match</span>" +
          "</div>" +
          '<div class="meter-track"><div class="meter-fill" style="width:' + Number(r.score) + '%;"></div></div>' +
          '<p class="card-desc" style="font-size:0.9rem;">' + esc(r.short_description) + "</p>" +
          '<ul style="margin:0;padding-left:1.15rem;color:var(--text-secondary);font-size:0.86rem;">' +
          reasonsHtml +
          "</ul>" +
          '<div class="card-actions">' +
          '<a href="/sectors/' + encodeURIComponent(r.sector_slug) + '" class="btn btn-primary btn-sm">Explore Sector ' + window.PATHMATE.svgIcon("arrow-right", 14) + "</a>" +
          "</div>" +
          "</article>"
        );
      })
      .join("");
    resultsSection.style.display = "block";
    resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  form.addEventListener("submit", async function (e) {
    e.preventDefault();
    if (!validateCurrentStep()) return;

    var stressChecked = form.querySelector('input[name="stress_tolerance"]:checked');
    var payload = {
      education_level: document.getElementById("iq-education-level").value,
      current_qualification: document.getElementById("iq-qualification").value,
      preferred_subjects: collectChecked("preferred_subjects"),
      favorite_subject: document.getElementById("iq-favorite-subject").value,
      interests: collectChecked("interests"),
      work_hours: collectChecked("work_hours"),
      stress_tolerance: stressChecked ? stressChecked.value : "",
      work_environments: collectChecked("work_environments"),
      salary_expectations: collectChecked("salary_expectations"),
    };

    submitBtn.disabled = true;
    var origHtml = submitBtn.innerHTML;
    submitBtn.innerHTML = '<span class="spinner"></span> Calculating...';

    try {
      var res = await window.PATHMATE.apiFetch(form.getAttribute("data-submit-url"), {
        method: "POST",
        body: JSON.stringify(payload),
      });
      renderResults(res.results || []);
      window.PATHMATE.showToast("Matching sectors updated and saved to your profile.", "success");
    } catch (err) {
      window.PATHMATE.showToast(err.message || "Failed to evaluate questionnaire.", "error");
    } finally {
      submitBtn.disabled = false;
      submitBtn.innerHTML = origHtml;
    }
  });

  renderStep();
});
