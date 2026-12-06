/* Scroll Reveal & Reduced-Motion Aware Animations */

(function () {
  document.addEventListener("DOMContentLoaded", function () {
    var reveals = Array.from(document.querySelectorAll(".reveal"));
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

    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.01, rootMargin: "120px 0px 120px 0px" }
    );

    reveals.forEach(function (el) {
      var rect = el.getBoundingClientRect();
      if (rect.top < window.innerHeight + 120) {
        el.classList.add("is-visible");
      } else {
        observer.observe(el);
      }
    });

    // Ensure anchor jumps (e.g. Dashboard navbar links) never show unrevealed sections
    document.querySelectorAll('a[href^="#"]').forEach(function (link) {
      link.addEventListener("click", function () {
        var targetId = link.getAttribute("href").slice(1);
        var target = targetId ? document.getElementById(targetId) : null;
        if (target) {
          target.querySelectorAll(".reveal").forEach(function (el) {
            el.classList.add("is-visible");
          });
        }
      });
    });
  });
})();
