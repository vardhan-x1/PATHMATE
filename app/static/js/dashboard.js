/* Dashboard Section Scroll-Spy & Orbit AI Preview Micro-Interactions */

window.PATHMATE.registerPage("#dash-orbit-prompt", function () {
  var homeSec = document.getElementById("home");
  if (!homeSec || homeSec.getAttribute("data-pm-init") === "1") return;
  homeSec.setAttribute("data-pm-init", "1");

  if (typeof window._pmDashScrollCleanup === "function") {
    window._pmDashScrollCleanup();
    window._pmDashScrollCleanup = null;
  }

  var navLinks = Array.from(document.querySelectorAll("[data-scroll-spy]"));
  var sectionIds = ["home", "interests", "explore", "pathway", "orbit-ai"];
  var sections = sectionIds
    .map(function (id) {
      return document.getElementById(id);
    })
    .filter(Boolean);

  function setActive(id) {
    navLinks.forEach(function (link) {
      var active = link.getAttribute("data-scroll-spy") === id;
      link.classList.toggle("is-active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }

  function isProgrammaticLocked() {
    return window._pmDashScrollLockUntil && Date.now() < window._pmDashScrollLockUntil;
  }

  function cancelProgrammaticLock() {
    window._pmDashScrollLockUntil = 0;
  }

  function computeActiveSectionByPosition() {
    if (!sections.length) return "home";
    if (window.scrollY < 48) return "home";
    var nearBottom =
      window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 24;
    if (nearBottom) return sections[sections.length - 1].id;

    var nav = document.querySelector(".navbar");
    var navH = nav ? nav.getBoundingClientRect().height : 68;
    var marker = navH + Math.min(220, window.innerHeight * 0.28);
    var activeId = sections[0].id;
    for (var i = 0; i < sections.length; i += 1) {
      var rect = sections[i].getBoundingClientRect();
      if (rect.top <= marker) {
        activeId = sections[i].id;
      }
    }
    return activeId;
  }

  var observer = null;
  if ("IntersectionObserver" in window && sections.length) {
    observer = new IntersectionObserver(
      function () {
        if (isProgrammaticLocked()) return;
        setActive(computeActiveSectionByPosition());
      },
      { rootMargin: "-25% 0px -55% 0px", threshold: [0, 0.1, 0.25] }
    );
    sections.forEach(function (sec) {
      observer.observe(sec);
    });
  }

  function onScroll() {
    if (isProgrammaticLocked()) return;
    setActive(computeActiveSectionByPosition());
  }

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("wheel", cancelProgrammaticLock, { passive: true });
  window.addEventListener("touchstart", cancelProgrammaticLock, { passive: true });

  window._pmDashScrollCleanup = function () {
    if (observer) observer.disconnect();
    window.removeEventListener("scroll", onScroll);
    window.removeEventListener("wheel", cancelProgrammaticLock);
    window.removeEventListener("touchstart", cancelProgrammaticLock);
  };

  // Honor initial section hash cleanly (e.g. direct URL /dashboard#orbit-ai or browser refresh)
  var initialHashId = (window.location.hash || "").slice(1);
  if (initialHashId && document.getElementById(initialHashId)) {
    window.requestAnimationFrame(function () {
      if (window.PATHMATE && typeof window.PATHMATE.scrollToSection === "function") {
        window.PATHMATE.scrollToSection(initialHashId, { instant: true });
      }
    });
  } else {
    setActive(computeActiveSectionByPosition());
  }

  // Orbit AI Dashboard Preview Topic Switcher
  var TOPIC_SAMPLES = {
    roadmaps: {
      prompt: "What skills and pathway lead from Diploma CSE to Cloud Security?",
      heading: "Cloud Security Progression",
      points: [
        "Strengthen Linux networking, IAM, and Python scripting.",
        "Compare lateral-entry B.Tech vs entry cloud certifications.",
        "Build verifiable home-lab security documentation.",
      ],
    },
    study: {
      prompt: "How should I structure a 12-week study plan for TG EAPCET and coding?",
      heading: "12-Week Balanced Plan",
      points: [
        "Dedicate morning blocks to core Mathematics and Physics.",
        "Practice 45 minutes daily on Python and problem-solving.",
        "Reserve weekends for timed mock tests and error analysis.",
      ],
    },
    interviews: {
      prompt: "How can a polytechnic student prepare strong projects for internships?",
      heading: "Internship Readiness Checklist",
      points: [
        "Ship 2 documented full-stack or systems projects on GitHub.",
        "Prepare concise explanations of database schema tradeoffs.",
        "Practice core SQL joins, HTTP basics, and debugging live.",
      ],
    },
  };

  var topicButtons = Array.from(document.querySelectorAll("[data-orbit-topic]"));
  var promptEl = document.getElementById("dash-orbit-prompt");
  var replyEl = document.getElementById("dash-orbit-reply");

  if (topicButtons.length && promptEl && replyEl) {
    topicButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.getAttribute("data-orbit-topic");
        var sample = TOPIC_SAMPLES[key];
        if (!sample) return;

        topicButtons.forEach(function (other) {
          var active = other === btn;
          other.classList.toggle("is-active", active);
          other.setAttribute("aria-selected", active ? "true" : "false");
        });

        promptEl.textContent = sample.prompt;
        var esc =
          window.PATHMATE && window.PATHMATE.escapeHtml
            ? window.PATHMATE.escapeHtml
            : function (v) {
                return String(v);
              };
        replyEl.innerHTML =
          '<div class="dashboard-orbit-reply-heading">' +
          esc(sample.heading) +
          "</div>" +
          "<ul>" +
          sample.points
            .map(function (pt) {
              return "<li>" + esc(pt) + "</li>";
            })
            .join("") +
          "</ul>";

        var previewBody = promptEl.parentElement;
        if (previewBody) {
          previewBody.classList.remove("is-swapping");
          void previewBody.offsetWidth;
          previewBody.classList.add("is-swapping");
        }
      });
    });
  }
});
