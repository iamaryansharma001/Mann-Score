(() => {
  "use strict";

  const API_BASE = "";

  const form = document.getElementById("predict-form");
  const submitBtn = document.getElementById("submit-btn");
  const resetBtn = document.getElementById("reset-btn");
  const errorRetryBtn = document.getElementById("error-retry-btn");

  const stateIdle = document.getElementById("state-idle");
  const stateLoading = document.getElementById("state-loading");
  const stateResult = document.getElementById("state-result");
  const stateError = document.getElementById("state-error");

  const scoreNumberEl = document.getElementById("score-number");
  const scoreBandEl = document.getElementById("score-band");
  const scoreContextEl = document.getElementById("score-context");
  const gaugeFill = document.getElementById("gauge-fill");
  const errorLabelEl = document.getElementById("error-label");
  const errorCopyEl = document.getElementById("error-copy");

  const GAUGE_ARC_LENGTH = 314; // approx pi * r(100)

  // ---------------------------------------------------------
  // Draw tick marks on both gauges (0..10, every 2 units)
  // ---------------------------------------------------------
  function drawTicks() {
    document.querySelectorAll(".gauge-ticks").forEach((g) => {
      g.innerHTML = "";
      const cx = 120, cy = 140, rOuter = 100, rInner = 90;
      for (let i = 0; i <= 10; i += 2) {
        const angle = Math.PI - (i / 10) * Math.PI; // 180deg -> 0deg
        const x1 = cx + rOuter * Math.cos(angle);
        const y1 = cy - rOuter * Math.sin(angle);
        const x2 = cx + rInner * Math.cos(angle);
        const y2 = cy - rInner * Math.sin(angle);
        const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
        line.setAttribute("x1", x1.toFixed(1));
        line.setAttribute("y1", y1.toFixed(1));
        line.setAttribute("x2", x2.toFixed(1));
        line.setAttribute("y2", y2.toFixed(1));
        g.appendChild(line);
      }
    });
  }
  drawTicks();

  // ---------------------------------------------------------
  // Segmented control (stress_level) wiring
  // ---------------------------------------------------------
  const segGroup = document.getElementById("stress_level_group");
  const stressHiddenInput = document.getElementById("stress_level");
  segGroup.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      segGroup.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      stressHiddenInput.value = btn.dataset.value;
      clearFieldError(stressHiddenInput);
    });
  });

  // ---------------------------------------------------------
  // Field-level error helpers
  // ---------------------------------------------------------
  function fieldWrapper(input) {
    return input.closest(".field");
  }

  function setFieldError(input, message) {
    const wrap = fieldWrapper(input);
    if (!wrap) return;
    wrap.classList.add("field-error");
    const msgEl = wrap.querySelector(".error-msg");
    if (msgEl) msgEl.textContent = message;
  }

  function clearFieldError(input) {
    const wrap = fieldWrapper(input);
    if (!wrap) return;
    wrap.classList.remove("field-error");
    const msgEl = wrap.querySelector(".error-msg");
    if (msgEl) msgEl.textContent = "";
  }

  function clearAllErrors() {
    form.querySelectorAll(".field").forEach((f) => f.classList.remove("field-error"));
    form.querySelectorAll(".error-msg").forEach((m) => (m.textContent = ""));
  }

  // ---------------------------------------------------------
  // Client-side validation mirroring the StudentData model
  // ---------------------------------------------------------
  function validate(payload) {
    const errors = [];

    const numericChecks = [
      ["age", 10, 100],
      ["avg_daily_usage_hours", 0, 24],
      ["daily_unlocks", 0, Infinity],
      ["study_hours", 0, 24],
      ["physical_activity_hours", 0, 24],
      ["sleep_hours_per_night", 0, 24],
    ];

    numericChecks.forEach(([key, min, max]) => {
      const input = document.getElementById(key);
      const val = payload[key];
      if (val === "" || val === null || Number.isNaN(val)) {
        errors.push([input, "This field is required."]);
      } else if (val < min || val > max) {
        errors.push([input, `Must be between ${min} and ${max === Infinity ? "0+" : max}.`]);
      }
    });

    ["gender", "country", "academic_level", "most_used_platform", "purpose_of_use"].forEach((key) => {
      const input = document.getElementById(key);
      if (!payload[key] || String(payload[key]).trim() === "") {
        errors.push([input, "This field is required."]);
      }
    });

    if (!payload.stress_level) {
      errors.push([stressHiddenInput, "Pick a stress level."]);
    }

    return errors;
  }

  // ---------------------------------------------------------
  // Gather form data into the exact StudentData shape
  // ---------------------------------------------------------
  function collectPayload() {
    const fd = new FormData(form);
    return {
      age: fd.get("age") === "" ? NaN : parseInt(fd.get("age"), 10),
      gender: fd.get("gender") || "",
      country: (fd.get("country") || "").trim(),
      academic_level: fd.get("academic_level") || "",
      most_used_platform: fd.get("most_used_platform") || "",
      purpose_of_use: fd.get("purpose_of_use") || "",
      avg_daily_usage_hours: fd.get("avg_daily_usage_hours") === "" ? NaN : parseFloat(fd.get("avg_daily_usage_hours")),
      daily_unlocks: fd.get("daily_unlocks") === "" ? NaN : parseInt(fd.get("daily_unlocks"), 10),
      study_hours: fd.get("study_hours") === "" ? NaN : parseFloat(fd.get("study_hours")),
      physical_activity_hours: fd.get("physical_activity_hours") === "" ? NaN : parseFloat(fd.get("physical_activity_hours")),
      sleep_hours_per_night: fd.get("sleep_hours_per_night") === "" ? NaN : parseFloat(fd.get("sleep_hours_per_night")),
      stress_level: fd.get("stress_level") || "",
    };
  }

  // ---------------------------------------------------------
  // UI state switching
  // ---------------------------------------------------------
  function showState(name) {
    [stateIdle, stateLoading, stateResult, stateError].forEach((el) => (el.hidden = true));
    ({ idle: stateIdle, loading: stateLoading, result: stateResult, error: stateError }[name]).hidden = false;
  }

  function setSubmitting(isSubmitting) {
    submitBtn.disabled = isSubmitting;
    submitBtn.classList.toggle("loading", isSubmitting);
  }

  function bandFor(score) {
    if (score < 4) {
      return {
        label: "Signal: strained",
        context: "Your responses suggest elevated strain right now. Small shifts in sleep or screen time can go a long way.",
      };
    }
    if (score < 7) {
      return {
        label: "Signal: balanced",
        context: "Your rhythm looks fairly steady, with some room to recover and reset.",
      };
    }
    return {
      label: "Signal: strong",
      context: "Your habits point to a well-supported, resilient baseline. Keep it up.",
    };
  }

  function renderResult(score, extra) {
    const clamped = Math.max(0, Math.min(10, score));
    const { label, context } = bandFor(clamped);

    scoreNumberEl.textContent = score.toFixed(2);
    scoreBandEl.textContent = label;
    scoreContextEl.textContent = context;
    renderCoaching(score, extra || {});

    // reset then animate the arc fill on next frame
    gaugeFill.style.transition = "none";
    gaugeFill.style.strokeDashoffset = String(GAUGE_ARC_LENGTH);
    requestAnimationFrame(() => {
      gaugeFill.style.transition = "";
      const offset = GAUGE_ARC_LENGTH * (1 - clamped / 10);
      gaugeFill.style.strokeDashoffset = String(offset);
    });

    showState("result");
  }

  // ---------------------------------------------------------
  // Coach card, what-if levers, helpline, proof line
  // ---------------------------------------------------------
  const coachEl = document.getElementById("coach");
  const coachPlanEl = document.getElementById("coach-plan");
  const coachErrorEl = document.getElementById("coach-error");
  const leversEl = document.getElementById("levers");
  const leversListEl = document.getElementById("levers-list");
  const resultHelplineEl = document.getElementById("result-helpline");
  const poweredEl = document.getElementById("powered");

  function renderCoaching(score, extra) {
    // Gemini's wording replaces the built-in text when the coach answered.
    // All text is inserted with textContent, never as HTML.
    const c = extra.coaching;
    coachPlanEl.textContent = "";
    if (c) {
      scoreBandEl.textContent = c.signal_label;
      scoreContextEl.textContent = c.primary_driver;
      (c.action_plan || []).forEach((a) => {
        const li = document.createElement("li");
        const tag = document.createElement("span");
        tag.className = "tag " + (a.source === "model" ? "tag-model" : "tag-general");
        tag.textContent = a.source === "model" ? "model" : "general";
        li.appendChild(tag);
        li.appendChild(document.createTextNode(" " + a.text));
        coachPlanEl.appendChild(li);
      });
    }
    coachEl.hidden = !c;

    const errMsg = extra.coaching_error || (c || extra.levers ? "" : "The AI coach is unavailable right now. Your score is still valid.");
    coachErrorEl.textContent = errMsg;
    coachErrorEl.hidden = !errMsg;

    leversListEl.textContent = "";
    const levers = Array.isArray(extra.levers) ? extra.levers : [];
    levers.forEach((l) => {
      const li = document.createElement("li");
      const small = Math.abs(l.delta) < 0.2;
      li.textContent = small
        ? `${l.change}: little effect (within the model's error)`
        : `${l.change}: about ${l.delta > 0 ? "+" : ""}${l.delta.toFixed(1)} (to ${l.new_score.toFixed(1)})`;
      leversListEl.appendChild(li);
    });
    leversEl.hidden = levers.length === 0;

    const showHelp = typeof extra.show_helpline === "boolean"
      ? extra.show_helpline
      : (score < 4.5 || stressHiddenInput.value === "Very High");
    resultHelplineEl.hidden = !showHelp;

    if (c && extra.gemini_model) {
      poweredEl.textContent = `Coach by ${extra.gemini_model} · ${extra.gemini_latency_ms} ms · scored by your trained model`;
      poweredEl.hidden = false;
    } else {
      poweredEl.hidden = true;
    }
  }

  function renderError(label, copy) {
    errorLabelEl.textContent = label;
    errorCopyEl.textContent = copy;
    showState("error");
  }

  // ---------------------------------------------------------
  // Parse FastAPI / Pydantic 422 error responses into
  // field-level messages where possible
  // ---------------------------------------------------------
  function applyServerValidationErrors(detail) {
    if (!Array.isArray(detail)) return false;
    let matched = false;
    detail.forEach((err) => {
      const field = Array.isArray(err.loc) ? err.loc[err.loc.length - 1] : null;
      const input = field ? document.getElementById(field) : null;
      const target = field === "stress_level" ? stressHiddenInput : input;
      if (target) {
        setFieldError(target, err.msg || "Invalid value.");
        matched = true;
      }
    });
    return matched;
  }

  // ---------------------------------------------------------
  // Submit handler
  // ---------------------------------------------------------
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearAllErrors();

    const payload = collectPayload();
    const clientErrors = validate(payload);

    if (clientErrors.length > 0) {
      clientErrors.forEach(([input, msg]) => input && setFieldError(input, msg));
      clientErrors[0][0]?.focus?.();
      return;
    }

    setSubmitting(true);
    showState("loading");

    try {
      const reqInit = {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      };
      let res = await fetch(`${API_BASE}/analyze`, reqInit);
      if (!res.ok && res.status !== 422) {
        // keep the score working even if the AI part fails
        res = await fetch(`${API_BASE}/predict`, reqInit);
      }

      if (res.status === 422) {
        const body = await res.json().catch(() => null);
        const matched = body && applyServerValidationErrors(body.detail);
        renderError(
          "Check your inputs",
          matched
            ? "The API rejected a few fields — details are marked on the form."
            : "The API rejected this submission. Please review your inputs and try again."
        );
        return;
      }

      if (!res.ok) {
        let detailMsg = `The API responded with status ${res.status}.`;
        const body = await res.json().catch(() => null);
        if (body && typeof body.detail === "string") detailMsg = body.detail;
        renderError("Prediction failed", detailMsg);
        return;
      }

      const data = await res.json();
      if (typeof data.predicted_mental_health_score !== "number") {
        renderError("Unexpected response", "The API responded, but the score was missing or malformed.");
        return;
      }

      renderResult(data.predicted_mental_health_score, data);
    } catch (err) {
      renderError(
        "Can't reach the server",
        "Couldn't reach the server. Please check your connection and try again."
      );
    } finally {
      setSubmitting(false);
    }
  });

  // ---------------------------------------------------------
  // Gemini intake: describe your day -> auto-fill the form
  // ---------------------------------------------------------
  const parseBtn = document.getElementById("parse-btn");
  const checkinText = document.getElementById("checkin-text");
  const aiStatus = document.getElementById("ai-status");
  const aiAssumed = document.getElementById("ai-assumed");
  const helplineCard = document.getElementById("helpline-card");

  const FIELD_LABELS = {
    age: "Age",
    gender: "Gender",
    country: "Country",
    academic_level: "Academic level",
    most_used_platform: "Most-used platform",
    purpose_of_use: "Primary purpose",
    avg_daily_usage_hours: "Avg. daily screen time",
    daily_unlocks: "Daily phone unlocks",
    study_hours: "Study hours",
    physical_activity_hours: "Physical activity",
    sleep_hours_per_night: "Sleep",
    stress_level: "Stress level",
  };
  const FIELD_KEYS = Object.keys(FIELD_LABELS);

  function fieldInput(key) {
    return key === "stress_level" ? stressHiddenInput : document.getElementById(key);
  }

  function setFieldValue(key, value) {
    if (key === "stress_level") {
      stressHiddenInput.value = value;
      segGroup.querySelectorAll(".seg-btn").forEach((b) =>
        b.classList.toggle("active", b.dataset.value === value)
      );
      return;
    }
    const el = document.getElementById(key);
    if (el) el.value = value;
  }

  function markAssumed(key, on) {
    const el = fieldInput(key);
    const wrap = el && el.closest(".field");
    if (wrap) wrap.classList.toggle("field-assumed", on);
  }

  // Editing a field (or tapping a stress button) means the user has checked it
  form.addEventListener("input", (e) => e.target.closest(".field")?.classList.remove("field-assumed"));
  form.addEventListener("change", (e) => e.target.closest(".field")?.classList.remove("field-assumed"));
  segGroup.addEventListener("click", () => segGroup.closest(".field")?.classList.remove("field-assumed"));

  parseBtn.addEventListener("click", async () => {
    const text = checkinText.value.trim();
    helplineCard.hidden = true;
    aiAssumed.hidden = true;

    if (text.length < 5) {
      aiStatus.textContent = "Write a sentence or two first.";
      return;
    }

    parseBtn.disabled = true;
    aiStatus.textContent = "Gemini is reading your description…";

    try {
      const res = await fetch(`${API_BASE}/parse-checkin`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => null);
        aiStatus.textContent =
          body && typeof body.detail === "string"
            ? body.detail
            : "Couldn't read that right now. Please fill the form manually.";
        return;
      }

      const data = await res.json();
      clearAllErrors();

      FIELD_KEYS.forEach((key) => {
        if (data[key] !== undefined && data[key] !== null) setFieldValue(key, data[key]);
      });

      const assumed = (Array.isArray(data.assumed_fields) ? data.assumed_fields : [])
        .map((s) => String(s).trim().toLowerCase())
        .filter((k) => FIELD_KEYS.includes(k));
      FIELD_KEYS.forEach((key) => markAssumed(key, assumed.includes(key)));

      if (assumed.length > 0) {
        aiAssumed.textContent =
          "Gemini had to guess: " + assumed.map((k) => FIELD_LABELS[k]).join(", ") +
          ". These are highlighted. Please correct them before reading your signal.";
        aiAssumed.hidden = false;
      }

      helplineCard.hidden = !data.distress_language;
      aiStatus.textContent = "Filled from your description. Please check every field before continuing.";
    } catch (err) {
      aiStatus.textContent = "Couldn't reach the server. Please fill the form manually.";
    } finally {
      parseBtn.disabled = false;
    }
  });

  // live-clear errors as the user edits
  form.querySelectorAll("input, select").forEach((el) => {
    el.addEventListener("input", () => clearFieldError(el));
    el.addEventListener("change", () => clearFieldError(el));
  });

  resetBtn.addEventListener("click", () => {
    showState("idle");
  });

  errorRetryBtn.addEventListener("click", () => {
    showState("idle");
  });
})();
