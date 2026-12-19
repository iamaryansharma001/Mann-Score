import sys

def read(p):
    return open(p, encoding="utf-8").read()

def write(p, s):
    open(p, "w", encoding="utf-8").write(s)

def swap(text, old, new, label):
    assert text.count(old) == 1, "Could not find (exactly once): " + label
    return text.replace(old, new, 1)

gs = read("gemini_service.py")
mn = read("main.py")
html = read("index.html")
js = read("script.js")
css = read("style.css")

if "class Action(" in gs or 'id="coach"' in html:
    sys.exit("Stage 5 is already applied. Nothing changed.")

# ---------------- backend: tag every tip as model-backed or general ----------------
gs = swap(gs, "class Coaching(BaseModel):",
"""class Action(BaseModel):
    text: str = Field(description="One short, concrete sentence the student can do in the next 24 hours.")
    source: Literal['model', 'general'] = Field(description="'model' only if this tip acts on a lever with delta 0.2 or more; otherwise 'general'.")


class Coaching(BaseModel):""", "Coaching class")
gs = swap(gs, "    action_plan: List[str] = Field(min_length=3, max_length=3,\n                                   description=",
              "    action_plan: List[Action] = Field(min_length=3, max_length=3,\n                                      description=", "action_plan field")
gs = swap(gs, 'You may mention a score change only as "about +0.4", using delta values from the facts.',
              'You may mention a score change only as "about +0.4", using delta values from the facts. For each action set source to \'model\' only if it directly acts on a lever with delta 0.2 or more, otherwise \'general\'; put the \'model\' actions first.',
              "prompt sentence")

mn = swap(mn, "class CoachingOut(BaseModel):\n    signal_label: str\n    primary_driver: str\n    action_plan: List[str]",
"""class ActionOut(BaseModel):
    text: str
    source: str


class CoachingOut(BaseModel):
    signal_label: str
    primary_driver: str
    action_plan: List[ActionOut]""", "CoachingOut")
mn = swap(mn, "        c = coach(profile, result)\n",
"""        c = coach(profile, result)
        # Only the first N tips can be 'model' tips, where N = levers that clearly help
        useful = sum(1 for l in result["levers"] if l["delta"] >= 0.2)
        plan = [ActionOut(text=a.text, source=("model" if (i < useful and a.source == "model") else "general"))
                for i, a in enumerate(c.action_plan)]
""", "coach call")
mn = swap(mn, "            action_plan=c.action_plan,", "            action_plan=plan,", "action_plan assignment")

# ---------------- frontend: HTML ----------------
html = swap(html, '<p class="score-context" id="score-context"></p>',
'''<p class="score-context" id="score-context"></p>

        <div class="coach" id="coach" hidden>
          <h3 class="coach-h">Your next 24 hours</h3>
          <ol class="coach-plan" id="coach-plan"></ol>
          <p class="coach-legend"><span class="tag tag-model">model</span> backed by your model's estimate &nbsp; <span class="tag tag-general">general</span> common-sense habit</p>
        </div>
        <p class="coach-error" id="coach-error" hidden></p>

        <div class="levers" id="levers" hidden>
          <h3 class="coach-h">What the model estimates</h3>
          <ul class="levers-list" id="levers-list"></ul>
          <p class="levers-note">Estimates from patterns in a student dataset. They are not promises or medical findings.</p>
        </div>

        <div class="helpline-card" id="result-helpline" hidden>
          <strong>You don't have to handle this alone.</strong>
          <p>If things feel heavy right now, please talk to someone you trust. In India, Tele-MANAS offers free, 24x7 support: call <strong>14416</strong>.</p>
          <p class="helpline-note">This tool gives a wellness estimate, not a diagnosis or clinical advice.</p>
        </div>

        <p class="powered" id="powered" hidden></p>''', "score-context")
html = swap(html, '<p class="error-copy" id="error-copy"></p>',
            '<p class="error-label" id="error-label"></p>\n        <p class="error-copy" id="error-copy"></p>', "error-copy")
html = swap(html, "Running your habits through the model.",
            "Scoring with the model, then asking the AI coach (a few seconds)…", "loading copy")

# ---------------- frontend: JS ----------------
js = swap(js, """      const res = await fetch(`${API_BASE}/predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });""",
"""      const reqInit = {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      };
      let res = await fetch(`${API_BASE}/analyze`, reqInit);
      if (!res.ok && res.status !== 422) {
        // keep the score working even if the AI part fails
        res = await fetch(`${API_BASE}/predict`, reqInit);
      }""", "predict fetch")
js = swap(js, "renderResult(data.predicted_mental_health_score);",
              "renderResult(data.predicted_mental_health_score, data);", "renderResult call")
js = swap(js, "function renderResult(score) {", "function renderResult(score, extra) {", "renderResult signature")
js = swap(js, "    scoreContextEl.textContent = context;\n",
              "    scoreContextEl.textContent = context;\n    renderCoaching(score, extra || {});\n", "renderResult body")
js = swap(js, "  function renderError(label, copy) {",
r"""  // ---------------------------------------------------------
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

  function renderError(label, copy) {""", "renderError anchor")

js = swap(js, "`Couldn't connect to ${API_BASE}. Make sure the backend is running (uvicorn main:app --port 2200 --reload) and reachable from this page.`",
              '"Couldn\'t reach the server. Please check your connection and try again."', "connection error text")

# ---------------- frontend: CSS ----------------
css += r"""

/* =========================================================
   COACH CARD, LEVERS, PROOF LINE
   ========================================================= */
.coach, .levers { margin-top: 18px; text-align: left; }
.coach-h { font-family: var(--font-display); font-size: 18px; margin: 0 0 8px; }
.coach-plan { margin: 0; padding-left: 20px; }
.coach-plan li { margin-bottom: 8px; }
.tag {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 11px;
  border-radius: 999px;
  padding: 1px 8px;
  margin-right: 4px;
}
.tag-model { background: var(--pine); color: #fff; }
.tag-general { background: var(--paper-deep); color: var(--ink-soft); }
.coach-legend, .levers-note { color: var(--ink-soft); font-size: 13px; margin: 8px 0 0; }
.coach-error {
  margin: 14px 0 0;
  padding: 8px 12px;
  background: #FFF6DC;
  border-left: 3px solid var(--amber);
  border-radius: 4px;
  font-size: 14px;
}
.levers-list { margin: 0; padding-left: 20px; font-size: 14px; }
.levers-list li { margin-bottom: 4px; }
.result-panel .helpline-card { text-align: left; }
.powered { margin: 14px 0 0; font-family: var(--font-mono); font-size: 12px; color: var(--ink-soft); }
.error-label { font-weight: 600; margin: 0 0 4px; }
"""

write("gemini_service.py", gs)
write("main.py", mn)
write("index.html", html)
write("script.js", js)
write("style.css", css)
print("Stage 5 applied: gemini_service.py, main.py, index.html, script.js, style.css")
