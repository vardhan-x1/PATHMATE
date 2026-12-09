/* PATHMATE Documentation Page: Section Scroll-Spy & Searchable Categorized FAQ Accordion */

window.PATHMATE.registerPage(".doc-workspace", function () {
  var docRoot = document.querySelector(".doc-workspace");
  if (!docRoot || docRoot.getAttribute("data-pm-init") === "1") return;
  docRoot.setAttribute("data-pm-init", "1");

  // 1. Documentation Table of Contents Scroll-Spy
  var navLinks = Array.from(document.querySelectorAll("[data-doc-nav]"));
  var docSections = Array.from(document.querySelectorAll(".doc-section[id]"));

  function setActiveDocNav(id) {
    navLinks.forEach(function (link) {
      link.classList.toggle("is-active", link.getAttribute("data-doc-nav") === id);
    });
  }

  if (navLinks.length && docSections.length) {
    navLinks.forEach(function (link) {
      link.addEventListener("click", function () {
        var targetId = link.getAttribute("data-doc-nav");
        if (targetId) {
          setActiveDocNav(targetId);
          var targetEl = document.getElementById(targetId);
          if (targetEl) {
            targetEl.classList.add("is-visible");
          }
        }
      });
    });

    if ("IntersectionObserver" in window) {
      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              setActiveDocNav(entry.target.id);
            }
          });
        },
        { rootMargin: "-22% 0px -64% 0px", threshold: 0.02 }
      );
      docSections.forEach(function (sec) {
        observer.observe(sec);
      });
    }
  }

  // 2. Migrated FAQ Accordion, Search, Category Filter & Keyboard Navigation
  var searchInput = document.getElementById("faq-search-input");
  var clearBtn = document.getElementById("faq-search-clear");
  var resetBtn = document.getElementById("faq-reset-filters");
  var countEl = document.getElementById("faq-result-count");
  var emptyEl = document.getElementById("faq-empty-state");
  var sections = Array.from(document.querySelectorAll("[data-faq-section]"));
  var catBtns = Array.from(document.querySelectorAll("[data-faq-cat]"));
  var triggers = Array.from(document.querySelectorAll(".accordion-trigger"));
  var activeCategory = "all";

  function setItemOpen(item, shouldOpen) {
    if (!item) return;
    item.classList.toggle("is-open", shouldOpen);
    var trigger = item.querySelector(".accordion-trigger");
    if (trigger) {
      trigger.setAttribute("aria-expanded", shouldOpen ? "true" : "false");
    }
  }

  function applyFilters() {
    var q = (searchInput ? searchInput.value : "").trim().toLowerCase();
    if (clearBtn) {
      clearBtn.style.display = q ? "inline-flex" : "none";
    }

    var visibleCount = 0;

    sections.forEach(function (sec) {
      var secSlug = sec.getAttribute("data-faq-section");
      var catMatches = activeCategory === "all" || secSlug === activeCategory;
      var secItems = Array.from(sec.querySelectorAll("[data-faq-item]"));
      var secVisible = 0;

      secItems.forEach(function (item) {
        var text = item.getAttribute("data-faq-search") || "";
        var queryMatches = !q || text.indexOf(q) !== -1;
        var show = catMatches && queryMatches;
        item.style.display = show ? "" : "none";
        if (show) {
          secVisible += 1;
          visibleCount += 1;
          if (q) {
            setItemOpen(item, true);
          }
        }
      });

      sec.style.display = secVisible > 0 ? "" : "none";
    });

    if (countEl) {
      countEl.textContent = visibleCount + (visibleCount === 1 ? " Question" : " Questions");
    }
    if (emptyEl) {
      emptyEl.style.display = visibleCount === 0 ? "block" : "none";
    }
  }

  triggers.forEach(function (trigger) {
    trigger.addEventListener("click", function () {
      var item = trigger.closest(".accordion-item");
      if (!item) return;
      var isOpen = !item.classList.contains("is-open");
      setItemOpen(item, isOpen);
    });

    trigger.addEventListener("keydown", function (e) {
      var visibleTriggers = triggers.filter(function (t) {
        var parentItem = t.closest("[data-faq-item]");
        var parentSection = t.closest("[data-faq-section]");
        if (parentItem && parentItem.style.display === "none") return false;
        if (parentSection && parentSection.style.display === "none") return false;
        return true;
      });
      var idx = visibleTriggers.indexOf(trigger);
      if (idx === -1) return;

      if (e.key === "ArrowDown") {
        e.preventDefault();
        visibleTriggers[(idx + 1) % visibleTriggers.length].focus();
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        visibleTriggers[(idx - 1 + visibleTriggers.length) % visibleTriggers.length].focus();
      }
    });
  });

  catBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activeCategory = btn.getAttribute("data-faq-cat") || "all";
      catBtns.forEach(function (b) {
        b.classList.toggle("is-active", b === btn);
      });
      applyFilters();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", applyFilters);
    searchInput.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && searchInput.value) {
        searchInput.value = "";
        applyFilters();
      }
    });
  }

  if (clearBtn && searchInput) {
    clearBtn.addEventListener("click", function () {
      searchInput.value = "";
      applyFilters();
      searchInput.focus();
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      activeCategory = "all";
      catBtns.forEach(function (b) {
        b.classList.toggle("is-active", b.getAttribute("data-faq-cat") === "all");
      });
      if (searchInput) searchInput.value = "";
      applyFilters();
    });
  }
});
