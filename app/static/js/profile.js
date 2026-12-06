/* Profile Page JS: Tabs, Saved Item Removal, Email Change OTP Flow */

document.addEventListener("DOMContentLoaded", function () {
  var tabBtns = Array.from(document.querySelectorAll("[data-profile-tab]"));
  var panes = Array.from(document.querySelectorAll("[data-profile-pane]"));

  tabBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var target = btn.getAttribute("data-profile-tab");
      tabBtns.forEach(function (b) { b.classList.toggle("is-active", b === btn); });
      panes.forEach(function (p) {
        p.classList.toggle("is-active", p.getAttribute("data-profile-pane") === target);
      });
    });
  });

  document.querySelectorAll(".js-remove-saved").forEach(function (btn) {
    btn.addEventListener("click", async function () {
      var url = btn.getAttribute("data-remove-url");
      try {
        await window.PATHMATE.apiFetch(url, { method: "DELETE" });
        var card = btn.closest("[data-saved-card]");
        var pane = btn.closest("[data-profile-pane]");
        if (card) card.remove();
        if (pane) {
          var paneName = pane.getAttribute("data-profile-pane");
          var remaining = pane.querySelectorAll("[data-saved-card]").length;
          var tabBtn = document.querySelector('[data-profile-tab="' + paneName + '"]');
          if (tabBtn) {
            tabBtn.innerHTML = tabBtn.innerHTML.replace(/\(\d+\)/, "(" + remaining + ")");
          }
        }
        window.PATHMATE.showToast("Removed from saved items", "info", {
          icon: "bookmark",
          dedupeKey: "save-feedback",
        });
      } catch (err) {
        window.PATHMATE.showToast(err.message || "Could not remove item.", "error");
      }
    });
  });

  var emailForm = document.getElementById("email-change-form");
  var sendBtn = document.getElementById("sec-send-email-otp");
  var newEmailInput = document.getElementById("sec-new-email");
  var otpInput = document.getElementById("sec-email-otp");

  if (sendBtn && emailForm) {
    sendBtn.addEventListener("click", async function () {
      var email = (newEmailInput.value || "").trim();
      if (!email || email.indexOf("@") === -1) {
        window.PATHMATE.showToast("Please enter a valid new email address.", "error");
        return;
      }
      sendBtn.disabled = true;
      try {
        var res = await window.PATHMATE.apiFetch(emailForm.getAttribute("data-send-url"), {
          method: "POST",
          body: JSON.stringify({ new_email: email }),
        });
        window.PATHMATE.showToast(res.message || "OTP sent to new email.", "success");
      } catch (err) {
        window.PATHMATE.showToast(err.message || "Could not send OTP.", "error");
      } finally {
        sendBtn.disabled = false;
      }
    });

    emailForm.addEventListener("submit", async function (e) {
      e.preventDefault();
      try {
        var res = await window.PATHMATE.apiFetch(emailForm.getAttribute("data-verify-url"), {
          method: "POST",
          body: JSON.stringify({
            new_email: (newEmailInput.value || "").trim(),
            otp: (otpInput.value || "").trim(),
          }),
        });
        window.PATHMATE.showToast(res.message || "Email updated!", "success");
        setTimeout(function () { window.location.reload(); }, 900);
      } catch (err) {
        window.PATHMATE.showToast(err.message || "Verification failed.", "error");
      }
    });
  }
});
