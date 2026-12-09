/* Unified Application Shell Navigation & Seamless Hybrid PJAX Controller */

(function () {
  var inFlightController = null;
  var loadingBarTimer = null;
  var _loadedScripts = {};

  function recordExistingScripts() {
    document.querySelectorAll("script[src]").forEach(function (s) {
      var src = s.getAttribute("src") || "";
      var base = src.split("?")[0];
      if (base) _loadedScripts[base] = true;
    });
  }

  function isExcludedPath(pathname) {
    return (
      pathname === "/logout" ||
      pathname === "/login" ||
      pathname === "/register" ||
      pathname === "/forgot-password" ||
      pathname === "/reset-password" ||
      pathname.indexOf("/api/") === 0 ||
      pathname.indexOf("/static/") === 0
    );
  }

  function setProgressState(state) {
    var bar = document.getElementById("pm-top-progress");
    if (!bar) return;
    if (loadingBarTimer) {
      clearTimeout(loadingBarTimer);
      loadingBarTimer = null;
    }
    if (state === "start") {
      bar.classList.remove("is-done");
      loadingBarTimer = setTimeout(function () {
        bar.classList.add("is-active");
      }, 90);
    } else if (state === "done") {
      bar.classList.remove("is-active");
      bar.classList.add("is-done");
      setTimeout(function () {
        bar.classList.remove("is-done");
      }, 220);
    } else {
      bar.classList.remove("is-active", "is-done");
    }
  }

  function syncActiveShellLinks(urlObj) {
    var path = urlObj.pathname;
    var hash = (urlObj.hash || "").toLowerCase();
    var effectiveDashHash = path === "/dashboard" ? (hash || "#home") : "";

    var allLinks = document.querySelectorAll(
      ".navbar-nav .nav-link, #mobile-nav-drawer .nav-link, #pm-profile-popover a.pm-popover-item"
    );
    allLinks.forEach(function (link) {
      var href = link.getAttribute("href") || "";
      if (!href || href.charAt(0) === "#") return;
      try {
        var linkUrl = new URL(href, window.location.origin);
        var linkHash = (linkUrl.hash || "").toLowerCase();

        var active = false;
        if (path === "/dashboard" && linkUrl.pathname === "/dashboard") {
          active = !linkHash || linkHash === effectiveDashHash;
        } else if (linkUrl.pathname === path && !linkHash) {
          active = true;
        } else if (path.indexOf("/sectors/") === 0 && linkUrl.pathname === "/explore") {
          active = true;
        }
        link.classList.toggle("is-active", active);
        if (active) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      } catch (err) {}
    });

    var profileTrigger = document.getElementById("pm-profile-trigger");
    if (profileTrigger) {
      var onAccountPage = path === "/account-settings" || path === "/saved";
      profileTrigger.classList.toggle("is-active", onAccountPage);
    }
  }

  function loadPageScriptsFromDoc(doc) {
    var scripts = Array.from(doc.querySelectorAll('script[data-page-script="1"]'));
    var pending = [];
    scripts.forEach(function (scriptEl) {
      var fullSrc = scriptEl.getAttribute("src") || "";
      var baseSrc = fullSrc.split("?")[0];
      if (!fullSrc || _loadedScripts[baseSrc]) return;
      _loadedScripts[baseSrc] = true;
      pending.push(
        new Promise(function (resolve) {
          var s = document.createElement("script");
          s.src = fullSrc;
          s.defer = true;
          s.setAttribute("data-page-script", "1");
          s.onload = resolve;
          s.onerror = resolve;
          document.body.appendChild(s);
        })
      );
    });
    return Promise.all(pending);
  }

  function closeOpenOverlays() {
    var drawer = document.getElementById("mobile-nav-drawer");
    var toggle = document.getElementById("mobile-nav-toggle");
    if (drawer && drawer.classList.contains("is-open")) {
      drawer.classList.remove("is-open");
      drawer.setAttribute("aria-hidden", "true");
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    }
    if (window.PATHMATE && typeof window.PATHMATE.closeProfileMenu === "function") {
      window.PATHMATE.closeProfileMenu();
    }
    if (window.PATHMATE && typeof window.PATHMATE.closeModal === "function") {
      document.querySelectorAll(".modal-overlay.is-open").forEach(function (m) {
        window.PATHMATE.closeModal(m.id);
      });
    }
    document.body.style.overflow = "";
  }

  async function navigateTo(targetUrl, options) {
    var opts = options || {};
    var urlObj;
    try {
      urlObj = new URL(targetUrl, window.location.origin);
    } catch (e) {
      window.location.assign(targetUrl);
      return;
    }

    if (urlObj.origin !== window.location.origin || isExcludedPath(urlObj.pathname)) {
      window.location.assign(urlObj.href);
      return;
    }

    if (inFlightController) {
      inFlightController.abort();
    }
    inFlightController = new AbortController();

    var currentMain = document.getElementById("main-content");
    if (!currentMain) {
      window.location.assign(urlObj.href);
      return;
    }

    closeOpenOverlays();
    setProgressState("start");
    currentMain.classList.add("is-navigating");

    try {
      var res = await fetch(urlObj.href, {
        method: "GET",
        credentials: "same-origin",
        signal: inFlightController.signal,
        headers: {
          "X-Requested-With": "PATHMATE-PJAX",
          Accept: "text/html",
        },
      });

      if (!res.ok) {
        window.location.assign(urlObj.href);
        return;
      }

      var finalUrlObj = new URL(res.url || urlObj.href, window.location.origin);
      if (isExcludedPath(finalUrlObj.pathname)) {
        window.location.assign(finalUrlObj.href);
        return;
      }

      var ctype = (res.headers.get("Content-Type") || "").toLowerCase();
      if (ctype.indexOf("text/html") === -1) {
        window.location.assign(finalUrlObj.href);
        return;
      }

      var html = await res.text();
      var parser = new DOMParser();
      var nextDoc = parser.parseFromString(html, "text/html");
      var nextMain = nextDoc.getElementById("main-content");
      var nextAuthMenu = nextDoc.getElementById("pm-profile-menu-wrap");
      var curAuthMenu = document.getElementById("pm-profile-menu-wrap");

      // If auth chrome presence changed (e.g., login/logout transition), perform native load
      if (!nextMain || Boolean(nextAuthMenu) !== Boolean(curAuthMenu)) {
        window.location.assign(finalUrlObj.href);
        return;
      }

      // Sync CSRF token
      var nextCsrf = nextDoc.querySelector('meta[name="csrf-token"]');
      var curCsrf = document.querySelector('meta[name="csrf-token"]');
      if (nextCsrf && curCsrf) {
        var tokenVal = nextCsrf.getAttribute("content") || "";
        curCsrf.setAttribute("content", tokenVal);
        document.querySelectorAll('.navbar input[name="csrf_token"], #mobile-nav-drawer input[name="csrf_token"]').forEach(function (inp) {
          inp.value = tokenVal;
        });
      }

      // Sync header center nav / breadcrumb strip
      var nextNavWrap = nextDoc.getElementById("navbar-center-slot");
      var curNavWrap = document.getElementById("navbar-center-slot");
      if (nextNavWrap && curNavWrap) {
        curNavWrap.innerHTML = nextNavWrap.innerHTML;
      }
      var nextDrawer = nextDoc.getElementById("mobile-nav-drawer");
      var curDrawer = document.getElementById("mobile-nav-drawer");
      if (nextDrawer && curDrawer) {
        curDrawer.innerHTML = nextDrawer.innerHTML;
      }

      // Sync flash container if any
      var nextFlash = nextDoc.getElementById("pm-flash-wrap");
      var curFlash = document.getElementById("pm-flash-wrap");
      if (curFlash) {
        curFlash.innerHTML = nextFlash ? nextFlash.innerHTML : "";
      }

      // Swap main workspace content smoothly
      currentMain.innerHTML = nextMain.innerHTML;
      currentMain.classList.remove("is-navigating");
      currentMain.classList.remove("is-entered");
      void currentMain.offsetWidth;
      currentMain.classList.add("is-entered");

      if (nextDoc.title) {
        document.title = nextDoc.title;
      }

      var pushTarget = urlObj.pathname + urlObj.search + urlObj.hash;
      if (!opts.isPopState) {
        history.pushState({ pjax: true, url: pushTarget }, "", pushTarget);
      }

      await loadPageScriptsFromDoc(nextDoc);

      if (window.PATHMATE && typeof window.PATHMATE.reinitWorkspace === "function") {
        window.PATHMATE.reinitWorkspace();
      }
      if (window.PATHMATE && typeof window.PATHMATE.runPageInits === "function") {
        window.PATHMATE.runPageInits();
      }

      syncActiveShellLinks(urlObj);

      if (urlObj.hash) {
        var targetId = urlObj.hash.slice(1);
        window.requestAnimationFrame(function () {
          if (window.PATHMATE && typeof window.PATHMATE.scrollToSection === "function") {
            window.PATHMATE.scrollToSection(targetId);
          } else {
            var anchorEl = targetId ? document.getElementById(targetId) : null;
            if (anchorEl) anchorEl.scrollIntoView({ behavior: "smooth", block: "start" });
          }
        });
      } else {
        window.scrollTo({ top: 0, behavior: "instant" });
      }

      setProgressState("done");
    } catch (err) {
      if (err && err.name === "AbortError") return;
      setProgressState("reset");
      window.location.assign(urlObj.href);
    }
  }

  function handleSameDashboardSection(urlObj, options) {
    var opts = options || {};
    var targetId = (urlObj.hash || "#home").slice(1) || "home";
    closeOpenOverlays();

    var pushTarget = urlObj.pathname + urlObj.search + (urlObj.hash || "#" + targetId);
    if (!opts.isPopState && window.location.pathname + window.location.search + window.location.hash !== pushTarget) {
      history.pushState({ pjax: true, url: pushTarget }, "", pushTarget);
    }

    syncActiveShellLinks(new URL(pushTarget, window.location.origin));
    if (window.PATHMATE && typeof window.PATHMATE.scrollToSection === "function") {
      window.PATHMATE.scrollToSection(targetId);
    } else {
      var el = document.getElementById(targetId);
      if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function initPjaxNavigation() {
    recordExistingScripts();
    syncActiveShellLinks(new URL(window.location.href));

    var navbar = document.querySelector(".navbar");
    if (!navbar) return;

    document.addEventListener("click", function (e) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) {
        return;
      }
      var link = e.target.closest("a[href]");
      if (!link) return;
      if (
        link.hasAttribute("download") ||
        link.hasAttribute("data-no-pjax") ||
        (link.getAttribute("target") && link.getAttribute("target") !== "_self")
      ) {
        return;
      }

      var rawHref = link.getAttribute("href") || "";
      if (!rawHref || rawHref.indexOf("mailto:") === 0 || rawHref.indexOf("tel:") === 0) {
        return;
      }
      if (rawHref.charAt(0) === "#") {
        closeOpenOverlays();
        return;
      }

      var urlObj;
      try {
        urlObj = new URL(link.href, window.location.origin);
      } catch (err) {
        return;
      }
      if (urlObj.origin !== window.location.origin || isExcludedPath(urlObj.pathname)) {
        return;
      }

      // Already on Dashboard and targeting a Dashboard section (or brand logo): smooth scroll without reload
      if (
        urlObj.pathname === "/dashboard" &&
        window.location.pathname === "/dashboard" &&
        urlObj.search === window.location.search &&
        document.getElementById("home")
      ) {
        e.preventDefault();
        handleSameDashboardSection(urlObj);
        return;
      }

      // Other same-page hash navigation: close overlays cleanly & let browser scroll
      if (
        urlObj.pathname === window.location.pathname &&
        urlObj.search === window.location.search &&
        urlObj.hash
      ) {
        closeOpenOverlays();
        syncActiveShellLinks(urlObj);
        return;
      }

      e.preventDefault();
      navigateTo(urlObj.href);
    });

    window.addEventListener("popstate", function () {
      var popUrl = new URL(window.location.href);
      if (
        popUrl.pathname === "/dashboard" &&
        document.getElementById("home") &&
        window.location.pathname === "/dashboard"
      ) {
        handleSameDashboardSection(popUrl, { isPopState: true });
        return;
      }
      navigateTo(window.location.href, { isPopState: true });
    });
  }

  document.addEventListener("DOMContentLoaded", initPjaxNavigation);
})();
