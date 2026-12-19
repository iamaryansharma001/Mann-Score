import joblib
import pandas as pd
from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import Literal
from fastapi.middleware.cors import CORSMiddleware

model = joblib.load('Mental_Health_Model.pkl')
top_countries = ['Other','India','USA','Canada','Australia','UK','Germany','Mexico','Turkey','France']

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


#A first Pydantic Model
class StudentData(BaseModel):
    age                     : int = Field(..., ge=10, le=100)
    gender                  : Literal['Male', 'Female']
    country                 : str
    academic_level          : Literal['Undergraduate', 'Graduate', 'High School']
    most_used_platform      : Literal['Facebook', 'LinkedIn', 'Instagram', 'Snapchat','Twitter','YouTube', 'TikTok', 'LINE', 'KakaoTalk', 'VKontakte', 'WhatsApp','WeChat']
    purpose_of_use          : Literal['Networking', 'Education', 'Entertainment', 'News']
    avg_daily_usage_hours   : float = Field(..., ge=0, le=24)
    daily_unlocks           : int   = Field(..., ge=0)
    study_hours             : float = Field(..., ge=0, le=24)
    physical_activity_hours : float = Field(..., ge=0, le=24)
    sleep_hours_per_night   : float = Field(..., ge=0, le=24)
    stress_level            : Literal['Medium', 'Low', 'Very High', 'High']




# Describe what we send back
class PredictionResponse(BaseModel):
    predicted_mental_health_score:float
    #6.777777 -> float




@app.get('/')
def home():
    return FileResponse("index.html")


@app.post('/predict', response_model=PredictionResponse) #6.77777
def predict(data: StudentData):
   
   country_group = data.country if data.country in top_countries else "Other"

   input_row = pd.DataFrame([{
        'Age'                       :data.age,
        'Gender'                    :data.gender,
        'Country'                   :data.country,
        'Academic_Level'            :data.academic_level,
        'Most_Used_Platform'        :data.most_used_platform,
        'Purpose_Of_Use'            :data.purpose_of_use,
        'Avg_Daily_Usage_Hours'     :data.avg_daily_usage_hours,
        'Daily_Unlocks'             :data.daily_unlocks,
        'Study_Hours'               :data.study_hours,
        'Physical_Activity_Hours'   :data.physical_activity_hours,
        'Sleep_Hours_Per_Night'     :data.sleep_hours_per_night,
        'Stress_Level'              :data.stress_level,
        'Grouped_country'           :country_group
   }])

   prediction = model.predict(input_row)[0] #6.77
   return PredictionResponse(predicted_mental_health_score=round(float(prediction),2))
from fastapi.responses import FileResponse

@app.get("/app")
def serve_index():
    return FileResponse("index.html")

@app.get("/style.css")
def serve_css():
    return FileResponse("style.css")

@app.get("/script.js")
def serve_js():
    return FileResponse("script.js")


# ---------- Gemini: natural-language check-in ----------
import logging
from fastapi import HTTPException
from gemini_service import parse_checkin, CheckIn


class CheckInText(BaseModel):
    text: str = Field(..., min_length=5, max_length=1000)


@app.post("/parse-checkin", response_model=CheckIn)
def parse_checkin_endpoint(body: CheckInText):
    try:
        return parse_checkin(body.text)
    except Exception:
        logging.exception("parse-checkin failed")
        raise HTTPException(status_code=502, detail="Gemini could not read that right now. Please fill the form manually.")


# ---------- ML score + what-if levers + Gemini coach ----------
import time
import logging
from typing import List, Optional
from analysis import analyze_student
from gemini_service import coach, MODEL as GEMINI_MODEL


class Lever(BaseModel):
    change: str
    new_score: float
    delta: float


class ActionOut(BaseModel):
    text: str
    source: str


class CoachingOut(BaseModel):
    signal_label: str
    primary_driver: str
    action_plan: List[ActionOut]


class AnalyzeResponse(BaseModel):
    predicted_mental_health_score: float
    band: str
    show_helpline: bool
    levers: List[Lever]
    coaching: Optional[CoachingOut] = None
    coaching_error: Optional[str] = None
    gemini_model: Optional[str] = None
    gemini_latency_ms: Optional[int] = None


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(data: StudentData):
    profile = data.model_dump()
    result = analyze_student(model, profile, top_countries)

    out = AnalyzeResponse(
        predicted_mental_health_score=result["score"],
        band=result["band"],
        show_helpline=result["show_helpline"],
        levers=result["levers"],
    )

    start = time.perf_counter()
    try:
        c = coach(profile, result)
        # Only the first N tips can be 'model' tips, where N = levers that clearly help
        useful = sum(1 for l in result["levers"] if l["delta"] >= 0.2)
        plan = [ActionOut(text=a.text, source=("model" if (i < useful and a.source == "model") else "general"))
                for i, a in enumerate(c.action_plan)]
        out.coaching = CoachingOut(
            signal_label=f"Signal: {result['band']} ({c.driver_tag})",
            primary_driver=c.primary_driver,
            action_plan=plan,
        )
        out.gemini_model = GEMINI_MODEL
        out.gemini_latency_ms = int((time.perf_counter() - start) * 1000)
    except Exception:
        logging.exception("coach failed")
        out.coaching_error = "The AI coach is unavailable right now. Your score above is still valid."
    return out
