/* Dashboard Section Scroll-Spy & Orbit AI Preview Micro-Interactions */

document.addEventListener("DOMContentLoaded", function () {
  var navLinks = Array.from(document.querySelectorAll("[data-scroll-spy]"));

  function setActive(id) {
    navLinks.forEach(function (link) {
      link.classList.toggle("is-active", link.getAttribute("data-scroll-spy") === id);
    });
  }

  if (navLinks.length) {
    var sections = navLinks
      .map(function (link) {
        return document.getElementById(link.getAttribute("data-scroll-spy"));
      })
      .filter(Boolean);

    navLinks.forEach(function (link) {
      link.addEventListener("click", function () {
        var targetId = link.getAttribute("data-scroll-spy");
        if (targetId) setActive(targetId);
      });
    });

    if ("IntersectionObserver" in window && sections.length) {
      var observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              setActive(entry.target.id);
            }
          });
        },
        { rootMargin: "-35% 0px -50% 0px", threshold: 0.05 }
      );
      sections.forEach(function (sec) {
        observer.observe(sec);
      });
    }

    window.addEventListener(
      "scroll",
      function () {
        if (window.scrollY < 80) {
          setActive("home");
        }
      },
      { passive: true }
    );
  }

  // Orbit AI Dashboard Preview Topic Switcher
  var TOPIC_SAMPLES = {
    roadmaps: {
      prompt: "What skills and pathway lead from Diploma CSE to Cloud Security?",
      heading: "Cloud Security Progression",
      points: [
        "Strengthen Linux networking, IAM, and Python scripting.",
        "Compare lateral-entry B.Tech vs entry cloud certifications.",
        "Build verifiable home-lab security documentation."
      ]
    },
    study: {
      prompt: "How should I structure a 12-week study plan for TG EAPCET and coding?",
      heading: "12-Week Balanced Plan",
      points: [
        "Dedicate morning blocks to core Mathematics and Physics.",
        "Practice 45 minutes daily on Python and problem-solving.",
        "Reserve weekends for timed mock tests and error analysis."
      ]
    },
    interviews: {
      prompt: "How can a polytechnic student prepare strong projects for internships?",
      heading: "Internship Readiness Checklist",
      points: [
        "Ship 2 documented full-stack or systems projects on GitHub.",
        "Prepare concise explanations of database schema tradeoffs.",
        "Practice core SQL joins, HTTP basics, and debugging live."
      ]
    }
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
        var esc = window.PATHMATE && window.PATHMATE.escapeHtml ? window.PATHMATE.escapeHtml : function (v) { return String(v); };
        replyEl.innerHTML =
          '<div class="dashboard-orbit-reply-heading">' + esc(sample.heading) + "</div>" +
          "<ul>" + sample.points.map(function (pt) { return "<li>" + esc(pt) + "</li>"; }).join("") + "</ul>";
      });
    });
  }
});
