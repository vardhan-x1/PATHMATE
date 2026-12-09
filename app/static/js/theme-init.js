(function () {
  try {
    var saved = localStorage.getItem("pathmate-theme");
    var theme = saved === "light" || saved === "dark" ? saved : "dark";
    document.documentElement.setAttribute("data-theme", theme);
  } catch (e) {
    document.documentElement.setAttribute("data-theme", "dark");
  }
  document.addEventListener("DOMContentLoaded", function () {
    var fontLink = document.getElementById("pm-fonts-css");
    if (fontLink && fontLink.media !== "all") {
      fontLink.media = "all";
    }
  });
})();
