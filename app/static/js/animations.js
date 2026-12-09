/* Scroll Reveal & Reduced-Motion Aware Animations (Supports Direct & PJAX Swaps) */

(function () {
  var activeObserver = null;

  function initAnimations() {
    var reveals = Array.from(document.querySelectorAll(".reveal:not(.is-visible), .reveal-stagger:not(.is-visible)"));
    if (!reveals.length) return;

    var reducedMotion =
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    function revealAll() {
      reveals.forEach(function (el) {
        el.classList.add("is-visible");
      });
    }

    if (reducedMotion || !("IntersectionObserver" in window)) {
      revealAll();
      return;
    }

    if (activeObserver) {
      activeObserver.disconnect();
    }

    activeObserver = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            activeObserver.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.01, rootMargin: "120px 0px 120px 0px" }
    );

    // Batch geometry reads before DOM writes to prevent forced reflow/layout thrashing
    var viewLimit = window.innerHeight + 120;
    var immediate = [];
    var deferred = [];
    for (var i = 0; i < reveals.length; i += 1) {
      var el = reveals[i];
      if (el.getBoundingClientRect().top < viewLimit) {
        immediate.push(el);
      } else {
        deferred.push(el);
      }
    }
    for (var j = 0; j < immediate.length; j += 1) {
      immediate[j].classList.add("is-visible");
    }
    for (var k = 0; k < deferred.length; k += 1) {
      activeObserver.observe(deferred[k]);
    }

    // Ensure anchor jumps never show unrevealed sections
    document.querySelectorAll('a[href^="#"]').forEach(function (link) {
      if (link.getAttribute("data-pm-anim-bound") === "1") return;
      link.setAttribute("data-pm-anim-bound", "1");
      link.addEventListener("click", function () {
        var targetId = link.getAttribute("href").slice(1);
        var target = targetId ? document.getElementById(targetId) : null;
        if (target) {
          target.querySelectorAll(".reveal, .reveal-stagger").forEach(function (el) {
            el.classList.add("is-visible");
          });
        }
      });
    });
  }

  if (window.PATHMATE) {
    window.PATHMATE.initAnimations = initAnimations;
  }
  document.addEventListener("DOMContentLoaded", initAnimations);
})();
