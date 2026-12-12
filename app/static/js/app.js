// AICTE Student Admission Verification Portal - Minimal Vanilla JS
(function () {
  "use strict";

  // Text size switcher (A-, A, A+)
  function initTextResizer() {
    var savedSize = localStorage.getItem("aicte_text_size") || "text-size-md";
    document.body.classList.remove("text-size-sm", "text-size-md", "text-size-lg");
    document.body.classList.add(savedSize);

    var buttons = document.querySelectorAll(".btn-text-size");
    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var size = this.getAttribute("data-size");
        var className = "text-size-" + size;
        document.body.classList.remove("text-size-sm", "text-size-md", "text-size-lg");
        document.body.classList.add(className);
        localStorage.setItem("aicte_text_size", className);
      });
    });
  }

  // Auto-refresh on checking page if present
  function initCheckingPoll() {
    var checkingBox = document.getElementById("checking-status-container");
    if (!checkingBox) return;

    var statusUrl = checkingBox.getAttribute("data-status-url");
    var resultsUrl = checkingBox.getAttribute("data-results-url");
    if (!statusUrl || !resultsUrl) return;

    var interval = setInterval(function () {
      fetch(statusUrl)
        .then(function (res) { return res.json(); })
        .then(function (data) {
          if (data && data.progress_pct !== undefined) {
            var progressBar = document.getElementById("progress-bar-fill");
            var progressText = document.getElementById("progress-text");
            if (progressBar) progressBar.style.width = data.progress_pct + "%";
            if (progressText) progressText.textContent = data.progress_pct + "%";

            if (data.state === "validated" || data.state === "complete" || data.state === "file_rejected") {
              clearInterval(interval);
              window.location.href = resultsUrl;
            }
          }
        })
        .catch(function () {
          // If fetch fails, user still has manual refresh link
        });
    }, 1500);
  }

  document.addEventListener("DOMContentLoaded", function () {
    initTextResizer();
    initCheckingPoll();
  });
})();
