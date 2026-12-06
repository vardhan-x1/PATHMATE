/* Auth Page JS: Send OTP countdown, loading states, client validation */

document.addEventListener("DOMContentLoaded", function () {
  var sendOtpBtn = document.getElementById("send-otp-btn");
  var emailInput = document.getElementById("reg-email");
  var hint = document.getElementById("otp-status-hint");
  var cooldownTimer = null;

  function startCooldown(seconds) {
    if (!sendOtpBtn) return;
    var remaining = seconds;
    sendOtpBtn.disabled = true;
    sendOtpBtn.textContent = "Wait " + remaining + "s";
    clearInterval(cooldownTimer);
    cooldownTimer = setInterval(function () {
      remaining -= 1;
      if (remaining <= 0) {
        clearInterval(cooldownTimer);
        sendOtpBtn.disabled = false;
        sendOtpBtn.textContent = "Send OTP";
      } else {
        sendOtpBtn.textContent = "Wait " + remaining + "s";
      }
    }, 1000);
  }

  if (sendOtpBtn && emailInput) {
    sendOtpBtn.addEventListener("click", async function () {
      var email = (emailInput.value || "").trim();
      if (!email || email.indexOf("@") === -1) {
        window.PATHMATE.showToast("Please enter a valid email address first.", "error");
        emailInput.focus();
        return;
      }

      sendOtpBtn.disabled = true;
      var origText = sendOtpBtn.textContent;
      sendOtpBtn.textContent = "Sending...";

      try {
        var res = await window.PATHMATE.apiFetch(sendOtpBtn.getAttribute("data-otp-url"), {
          method: "POST",
          body: JSON.stringify({ email: email }),
        });
        window.PATHMATE.showToast(res.message || "OTP sent!", "success");
        if (hint) {
          hint.textContent = res.message || "OTP sent. Check your inbox (valid for 10 minutes).";
          hint.style.color = "var(--accent-success)";
        }
        startCooldown(60);
      } catch (err) {
        window.PATHMATE.showToast(err.message || "Could not send OTP.", "error");
        if (hint) {
          hint.textContent = err.message || "Could not send OTP.";
          hint.style.color = "var(--accent-danger)";
        }
        sendOtpBtn.disabled = false;
        sendOtpBtn.textContent = origText;
      }
    });
  }

  var loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", function () {
      var btn = document.getElementById("login-submit-btn");
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Signing in...';
      }
    });
  }

  var registerForm = document.getElementById("register-form");
  if (registerForm) {
    registerForm.addEventListener("submit", function (e) {
      var pw = document.getElementById("reg-password");
      var cpw = document.getElementById("reg-confirm-password");
      if (pw && cpw && pw.value !== cpw.value) {
        e.preventDefault();
        window.PATHMATE.showToast("Passwords do not match.", "error");
        cpw.focus();
        return;
      }
      var btn = document.getElementById("register-submit-btn");
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Creating account...';
      }
    });
  }

  var forgotForm = document.getElementById("forgot-password-form");
  if (forgotForm) {
    forgotForm.addEventListener("submit", function () {
      var btn = document.getElementById("forgot-submit-btn");
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Sending link...';
      }
    });
  }

  var resetForm = document.getElementById("reset-password-form");
  if (resetForm) {
    resetForm.addEventListener("submit", function (e) {
      var pw = document.getElementById("reset-password");
      var cpw = document.getElementById("reset-confirm-password");
      if (pw && cpw && pw.value !== cpw.value) {
        e.preventDefault();
        window.PATHMATE.showToast("Passwords do not match.", "error");
        cpw.focus();
        return;
      }
      var btn = document.getElementById("reset-submit-btn");
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner"></span> Updating password...';
      }
    });
  }
});
