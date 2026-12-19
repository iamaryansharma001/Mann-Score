import sys

def read(p):
    return open(p, encoding="utf-8").read()

def write(p, s):
    open(p, "w", encoding="utf-8").write(s)

html = read("index.html")
js = read("script.js")
css = read("style.css")

if "ai-intake" in html or "parse-btn" in js:
    sys.exit("Already patched. Nothing changed.")

# ---------- index.html ----------
HEAD_OLD = "</head>S"
SECTION_OLD = '<section class="panel form-panel" aria-labelledby="form-heading">'
assert SECTION_OLD in html, "Could not find the form section in index.html"

INTAKE = r"""
    <div class="ai-intake" id="ai-intake">
      <label for="checkin-text" class="ai-label">Describe your day <span class="ai-tag">Gemini</span></label>
      <textarea id="checkin-text" rows="3" maxlength="1000" placeholder="e.g. I'm 20, slept 5.5 hrs, studied 3 hrs, unlocked my phone 190 times scrolling Instagram reels. Very stressed. (English or Hinglish)"></textarea>
      <div class="ai-row">
        <button type="button" class="ai-btn" id="parse-btn">Fill the form from my description</button>
        <span class="ai-status" id="ai-status" role="status"></span>
      </div>
      <p class="ai-note" id="ai-assumed" hidden></p>
      <div class="helpline-card" id="helpline-card" hidden>
        <strong>You don't have to handle this alone.</strong>
        <p>If things feel heavy right now, please talk to someone you trust. In India, Tele-MANAS offers free, 24x7 support: call <strong>14416</strong>.</p>
        <p class="helpline-note">This tool gives a wellness estimate, not a diagnosis or clinical advice.</p>
      </div>
    </div>
"""
html = html.replace(HEAD_OLD, "</head>")
html = html.replace(SECTION_OLD, SECTION_OLD + "\n" + INTAKE, 1)

# ---------- script.js ----------
ANCHOR = "  // live-clear errors as the user edits"
assert ANCHOR in js, "Could not find the anchor line in script.js"

JS_BLOCK = r"""  // ---------------------------------------------------------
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

"""
js = js.replace(ANCHOR, JS_BLOCK + ANCHOR, 1)

# ---------- style.css ----------
CSS_BLOCK = r"""

/* =========================================================
   GEMINI INTAKE
   ========================================================= */
.ai-intake {
  background: var(--pine-tint);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  padding: 16px;
  margin-bottom: 20px;
}
.ai-label { display: block; font-weight: 600; margin-bottom: 8px; }
.ai-tag {
  font-family: var(--font-mono);
  font-size: 11px;
  background: var(--pine);
  color: #fff;
  border-radius: 999px;
  padding: 2px 8px;
  margin-left: 6px;
  vertical-align: middle;
}
.ai-intake textarea {
  width: 100%;
  font: inherit;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--ink);
  resize: vertical;
}
.ai-intake textarea:focus { outline: 2px solid var(--pine); outline-offset: 1px; }
.ai-row { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-top: 10px; }
.ai-btn {
  background: var(--pine);
  color: #fff;
  border: 0;
  border-radius: var(--radius-sm);
  padding: 10px 16px;
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}
.ai-btn:hover { background: var(--pine-deep); }
.ai-btn:disabled { opacity: 0.75; cursor: progress; }
.ai-status { color: var(--ink-soft); font-size: 14px; }
.ai-note {
  margin: 10px 0 0;
  padding: 8px 12px;
  background: #FFF6DC;
  border-left: 3px solid var(--amber);
  border-radius: 4px;
  font-size: 14px;
}
.field.field-assumed input,
.field.field-assumed select,
.field.field-assumed .segmented {
  outline: 2px solid var(--amber);
  outline-offset: 1px;
  background: #FFFBEF;
}
.helpline-card {
  margin-top: 12px;
  padding: 12px 14px;
  background: #fff;
  border: 1px solid var(--coral);
  border-left-width: 5px;
  border-radius: var(--radius-sm);
}
.helpline-card p { margin: 6px 0 0; }
.helpline-note { color: var(--ink-soft); font-size: 13px; }
"""
css = css + CSS_BLOCK

write("index.html", html)
write("script.js", js)
write("style.css", css)
print("Frontend patched: index.html, script.js, style.css")
