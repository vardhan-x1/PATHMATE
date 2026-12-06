/* Dashboard Section Scroll-Spy */

document.addEventListener("DOMContentLoaded", function () {
  var navLinks = Array.from(document.querySelectorAll("[data-scroll-spy]"));
  if (!navLinks.length) return;

  var sections = navLinks
    .map(function (link) {
      return document.getElementById(link.getAttribute("data-scroll-spy"));
    })
    .filter(Boolean);

  function setActive(id) {
    navLinks.forEach(function (link) {
      link.classList.toggle("is-active", link.getAttribute("data-scroll-spy") === id);
    });
  }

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
});
