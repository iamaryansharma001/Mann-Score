import pandas as pd

# Realistic one-step changes, kept inside the range the model was trained on.
# (key, text shown to the student, StudentData field, change, lowest allowed, highest allowed)
LEVERS = [
    ("sleep",    "Sleep 1.5 hours more per night",    "sleep_hours_per_night",   +1.5, 3.6, 9.0),
    ("unlocks",  "Unlock your phone 40 fewer times",  "daily_unlocks",           -40,  62,  273),
    ("screen",   "Cut social media time by 1.5 hours", "avg_daily_usage_hours",  -1.5, 1.0, 8.8),
    ("activity", "Add 1 hour of physical activity",   "physical_activity_hours", +1.0, 0.0, 4.0),
]


def band_for(score: float) -> str:
    # Same thresholds as the website's original rules
    if score < 4:
        return "Strained"
    if score < 7:
        return "Balanced"
    return "Strong"


def to_row(d: dict, top_countries: list) -> dict:
    return {
        'Age': d['age'],
        'Gender': d['gender'],
        'Country': d['country'],
        'Academic_Level': d['academic_level'],
        'Most_Used_Platform': d['most_used_platform'],
        'Purpose_Of_Use': d['purpose_of_use'],
        'Avg_Daily_Usage_Hours': d['avg_daily_usage_hours'],
        'Daily_Unlocks': d['daily_unlocks'],
        'Study_Hours': d['study_hours'],
        'Physical_Activity_Hours': d['physical_activity_hours'],
        'Sleep_Hours_Per_Night': d['sleep_hours_per_night'],
        'Stress_Level': d['stress_level'],
        'Grouped_country': d['country'] if d['country'] in top_countries else 'Other',
    }


def analyze_student(model, d: dict, top_countries: list) -> dict:
    """Score the student, then re-score a few 'what if' versions of the same student.
    Everything here comes from the trained model, with no AI involved."""
    base_row = to_row(d, top_countries)

    rows, meta = [base_row], []
    for key, text, field, change, lo, hi in LEVERS:
        old = d[field]
        new = min(hi, max(lo, old + change))
        if isinstance(old, int):
            new = int(round(new))
        # skip if the habit is already at (or past) the edge of the realistic range,
        # so a 'more sleep' idea can never turn into 'less sleep'
        if (new - old) * change <= 0 or abs(new - old) < 0.05:
            continue
        changed = dict(d)
        changed[field] = new
        rows.append(to_row(changed, top_countries))
        meta.append(text)

    preds = model.predict(pd.DataFrame(rows))  # one batched call
    score = round(float(preds[0]), 2)

    levers = []
    for text, p in zip(meta, preds[1:]):
        new_score = round(float(p), 2)
        levers.append({"change": text, "new_score": new_score, "delta": round(new_score - score, 2)})
    levers.sort(key=lambda x: x["delta"], reverse=True)

    return {
        "score": score,
        "band": band_for(score),
        "show_helpline": score < 4.5 or d['stress_level'] == "Very High",
        "levers": levers,
    }
