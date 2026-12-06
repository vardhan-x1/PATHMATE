/* PATHMATE Scoped Opening Animation Controller (Index & Dashboard Entry) */
(function () {
  if (window.__pathmateIntroInitialized) return;
  window.__pathmateIntroInitialized = true;

  var root = document.documentElement;
  var overlay = document.getElementById("pm-opening-overlay");
  if (!overlay) return;

  var reducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  if (reducedMotion) {
    overlay.style.opacity = "0";
    overlay.style.pointerEvents = "none";
    window.setTimeout(function () {
      if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
      root.classList.remove("pathmate-intro-active", "pathmate-intro-leaving");
    }, 60);
    return;
  }

  root.classList.add("pathmate-intro-active");
  overlay.classList.add("pathmate-intro-active");

  var finished = false;
  function completeIntro() {
    if (finished) return;
    finished = true;
    root.classList.remove("pathmate-intro-active", "pathmate-intro-leaving");
    if (overlay && overlay.parentNode) {
      overlay.parentNode.removeChild(overlay);
    }
  }

  // Failsafe removal so the page can never stay covered
  var failsafeTimer = window.setTimeout(completeIntro, 2400);

  // Brief hold after 100% bar fill, then smooth 420ms fade-out (~1.85s total)
  window.setTimeout(function () {
    root.classList.add("pathmate-intro-leaving");
    overlay.classList.add("is-leaving");
  }, 1420);

  window.setTimeout(function () {
    window.clearTimeout(failsafeTimer);
    completeIntro();
  }, 1860);
})();
