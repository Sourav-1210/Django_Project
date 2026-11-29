// Academia–Industry Connect (AIC) Vanilla JavaScript Utilities
document.addEventListener("DOMContentLoaded", () => {
  // 1. Initialize Bootstrap Tooltips
  if (typeof bootstrap !== "undefined" && bootstrap.Tooltip) {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(tooltipTriggerEl => new bootstrap.Tooltip(tooltipTriggerEl));
  }

  // 2. Dynamic Initialization of Circular Compatibility Score Rings (Image 3)
  document.querySelectorAll(".aic-score-ring[data-score]").forEach((ring) => {
    const score = parseInt(ring.getAttribute("data-score") || "0", 10);
    ring.style.setProperty("--score-val", score);
    
    // Assign semantic color class if not already explicitly styled
    if (!ring.classList.contains("score-high") && !ring.classList.contains("score-fair") && !ring.classList.contains("score-low")) {
      if (score >= 70) {
        ring.classList.add("score-high");
      } else if (score >= 50) {
        ring.classList.add("score-fair");
      } else {
        ring.classList.add("score-low");
      }
    }
  });

  // 3. Assessment Quiz Timer
  const timerElement = document.getElementById("quiz-timer");
  if (timerElement) {
    let durationSeconds = parseInt(timerElement.getAttribute("data-duration-seconds") || "900", 10);
    const quizForm = document.getElementById("assessment-quiz-form");

    const timerInterval = setInterval(() => {
      durationSeconds--;
      if (durationSeconds <= 0) {
        clearInterval(timerInterval);
        alert("Time is up! Your assessment is being submitted automatically.");
        if (quizForm) quizForm.submit();
      } else {
        const minutes = Math.floor(durationSeconds / 60);
        const seconds = durationSeconds % 60;
        timerElement.textContent = `${minutes.toString().padStart(2, "0")}:${seconds.toString().padStart(2, "0")}`;
        if (durationSeconds < 120) {
          timerElement.classList.add("text-danger");
        }
      }
    }, 1000);
  }

  // 4. Dynamic Skill Requirements in Post Opportunity Form
  const addSkillRowBtn = document.getElementById("add-skill-row-btn");
  const skillRowsContainer = document.getElementById("skill-rows-container");

  if (addSkillRowBtn && skillRowsContainer) {
    addSkillRowBtn.addEventListener("click", () => {
      const template = document.getElementById("skill-row-template");
      if (template) {
        const clone = template.content.cloneNode(true);
        skillRowsContainer.appendChild(clone);
      }
    });

    skillRowsContainer.addEventListener("click", (e) => {
      if (e.target.closest(".remove-skill-row-btn")) {
        const row = e.target.closest(".skill-requirement-row");
        if (row) row.remove();
      }
    });
  }

  // 5. Password Visibility Toggle
  document.querySelectorAll(".password-toggle-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-target");
      const input = document.getElementById(targetId);
      if (input) {
        const isPassword = input.getAttribute("type") === "password";
        input.setAttribute("type", isPassword ? "text" : "password");
        const icon = btn.querySelector("i");
        if (icon) {
          icon.classList.toggle("bi-eye", !isPassword);
          icon.classList.toggle("bi-eye-slash", isPassword);
        }
        btn.setAttribute("aria-label", isPassword ? "Hide password" : "Show password");
      }
    });
  });

  // 6. Accidental Double Submit Prevention
  document.querySelectorAll("form[data-prevent-double-submit]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (form.checkValidity && !form.checkValidity()) {
        return;
      }
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn && !submitBtn.disabled) {
        setTimeout(() => {
          submitBtn.disabled = true;
          const origText = submitBtn.innerHTML;
          submitBtn.setAttribute("data-orig-text", origText);
          submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span> Submitting...';
        }, 10);
      }
    });
  });

  // 7. Clipboard Copy Helper (for verification tokens, shareable URLs)
  document.querySelectorAll("[data-copy-target]").forEach((copyBtn) => {
    copyBtn.addEventListener("click", () => {
      const targetId = copyBtn.getAttribute("data-copy-target");
      const targetEl = document.getElementById(targetId);
      const textToCopy = targetEl ? (targetEl.value || targetEl.textContent).trim() : "";
      
      if (textToCopy && navigator.clipboard) {
        navigator.clipboard.writeText(textToCopy).then(() => {
          const originalHTML = copyBtn.innerHTML;
          copyBtn.innerHTML = '<i class="bi bi-check-lg text-success"></i> Copied!';
          setTimeout(() => {
            copyBtn.innerHTML = originalHTML;
          }, 2000);
        });
      }
    });
  });
});
