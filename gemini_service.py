import os
from typing import Literal, List
from google import genai
from pydantic import BaseModel, Field

# The model name can be changed without editing code: export GEMINI_MODEL=...
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


class CheckIn(BaseModel):
    age: int
    gender: Literal['Male', 'Female']
    country: str
    academic_level: Literal['Undergraduate', 'Graduate', 'High School']
    most_used_platform: Literal['Facebook', 'LinkedIn', 'Instagram', 'Snapchat', 'Twitter', 'YouTube', 'TikTok', 'LINE', 'KakaoTalk', 'VKontakte', 'WhatsApp', 'WeChat']
    purpose_of_use: Literal['Networking', 'Education', 'Entertainment', 'News']
    avg_daily_usage_hours: float
    daily_unlocks: int
    study_hours: float
    physical_activity_hours: float
    sleep_hours_per_night: float
    stress_level: Literal['Low', 'Medium', 'High', 'Very High']
    assumed_fields: List[str] = Field(description="Names of fields the student did NOT state, so you had to guess a typical value.")
    distress_language: bool = Field(description="True only if the text mentions self-harm, hopelessness, or feeling unsafe.")


PROMPT = ("Extract this student's daily check-in into the schema. "
          "If a value is not stated, choose a typical value and list that field name in assumed_fields. "
          "Map stress words carefully: 'very high', 'bahut high', 'extreme' or 'unbearable' mean 'Very High'; "
          "'high' alone means 'High'. "
          "Phone unlocks mean daily_unlocks; hours of scrolling or social media mean avg_daily_usage_hours. "
          "The text may be English, Hindi or Hinglish.\n\nStudent text: ")


def parse_checkin(text: str) -> CheckIn:
    # The client is created here, not at import time, so a missing key
    # can never stop the rest of the app (like /predict) from starting.
    client = genai.Client()
    interaction = client.interactions.create(
        model=MODEL,
        input=PROMPT + text,
        response_format={"type": "text", "mime_type": "application/json",
                         "schema": CheckIn.model_json_schema()},
    )
    return CheckIn.model_validate_json(interaction.output_text)


# ---------- Wellness coach (uses the model's numbers, never makes its own) ----------
import json
from concurrent.futures import ThreadPoolExecutor

TOP_COUNTRIES = ['India', 'USA', 'Canada', 'Australia', 'UK', 'Germany', 'Mexico', 'Turkey', 'France']


class Action(BaseModel):
    text: str = Field(description="One short, concrete sentence the student can do in the next 24 hours.")
    source: Literal['model', 'general'] = Field(description="'model' only if this tip acts on a lever with delta 0.2 or more; otherwise 'general'.")


class Coaching(BaseModel):
    driver_tag: str = Field(description="2 to 4 words naming the main driver, like 'Short sleep and heavy unlocking'.")
    primary_driver: str = Field(description="1 or 2 plain sentences on the habit most responsible for this score.")
    action_plan: List[Action] = Field(min_length=3, max_length=3,
                                      description="Exactly 3 realistic micro-habits the student can do in the next 24 hours.")


COACH_PROMPT = """You are a supportive student wellness coach inside a non-clinical wellness app.
A trained regression model has ALREADY scored this student. Never recompute, change or invent scores.

Facts (JSON):
{facts}

'levers' show how the model's score would change if ONE habit changed; 'delta' is the score change.

Write:
- driver_tag: 2 to 4 words naming the main driver.
- primary_driver: 1 or 2 sentences naming the habit most responsible for the current score, using only the facts above.
- action_plan: exactly 3 realistic micro-habits a college student can do in the next 24 hours, with the biggest positive delta first. Skip levers whose delta is below 0.2, because the model's typical error is about 0.35 and smaller changes are noise. If fewer than 3 useful levers exist, fill the rest with general habit advice and no numbers. Do not write any score numbers inside the actions, because the app shows the estimates separately. For each action set source to 'model' only if it directly acts on a lever with delta 0.2 or more, otherwise 'general'; put the 'model' actions first.

Rules: warm, plain English, one short sentence per action. No diagnosis, no medical claims, no mention of illness or disorders. Stress is self-reported, so never just tell the student to 'reduce stress'; suggest concrete habits instead."""

_pool = ThreadPoolExecutor(max_workers=4)


def _coach(profile: dict, analysis: dict) -> Coaching:
    facts = {
        # Free-text country is replaced by a safe group so it can never carry instructions
        "profile": {**profile, "country": profile["country"] if profile["country"] in TOP_COUNTRIES else "Other"},
        "model_score_out_of_10": analysis["score"],
        "band": analysis["band"],
        "levers": [{"change": l["change"], "delta": l["delta"]} for l in analysis["levers"]],
    }
    client = genai.Client()
    interaction = client.interactions.create(
        model=MODEL,
        input=COACH_PROMPT.format(facts=json.dumps(facts, ensure_ascii=False)),
        response_format={"type": "text", "mime_type": "application/json",
                         "schema": Coaching.model_json_schema()},
    )
    return Coaching.model_validate_json(interaction.output_text)


def coach(profile: dict, analysis: dict, seconds: int = 25) -> Coaching:
    # A hard time limit, so a slow Gemini call can never freeze the page
    return _pool.submit(_coach, profile, analysis).result(timeout=seconds)
