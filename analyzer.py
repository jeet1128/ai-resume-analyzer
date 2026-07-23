import os
import json
import time
from typing import List
from dotenv import load_dotenv
from pypdf import PdfReader
from google import genai
from pydantic import BaseModel, Field, ValidationError


load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)


class ResumeAnalysisResult(BaseModel):
    score: int = Field(ge=0, le=100)
    score_label: str
    role_fit: int = Field(ge=0, le=25)
    skills_match: int = Field(ge=0, le=30)
    experience_match: int = Field(ge=0, le=20)
    ats_keywords: int = Field(ge=0, le=15)
    resume_quality: int = Field(ge=0, le=10)
    accuracy_note: str
    matched_keywords: List[str]
    missing_keywords: List[str]
    red_flags: List[str]
    strengths: List[str]
    missing_skills: List[str]
    suggestions: List[str]
    recommendation: str


def extract_text_from_pdf(file_path: str) -> str:
    reader = PdfReader(file_path)
    text = ""

    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"

    return text.strip()


def clean_json_response(response_text: str) -> dict:
    cleaned_response = response_text.strip()

    if cleaned_response.startswith("```json"):
        cleaned_response = cleaned_response.replace("```json", "").replace("```", "").strip()
    elif cleaned_response.startswith("```"):
        cleaned_response = cleaned_response.replace("```", "").strip()

    return json.loads(cleaned_response)


def get_score_label(score: int) -> str:
    if score >= 90:
        return "Excellent Match"
    elif score >= 75:
        return "Strong Match"
    elif score >= 60:
        return "Moderate Match"
    elif score >= 40:
        return "Weak Match"
    else:
        return "Poor Match"


def fallback_result(message: str) -> dict:
    return {
        "score": 0,
        "score_label": "Unable to Analyze",
        "role_fit": 0,
        "skills_match": 0,
        "experience_match": 0,
        "ats_keywords": 0,
        "resume_quality": 0,
        "accuracy_note": message,
        "matched_keywords": [],
        "missing_keywords": [],
        "red_flags": [message],
        "strengths": [],
        "missing_skills": [],
        "suggestions": [
            "Check the resume PDF format.",
            "Check the Gemini API key.",
            "Try again with a clearer resume and job description."
        ],
        "recommendation": message
    }


def build_prompt(resume_text: str, job_description: str) -> str:
    return f"""
You are a strict ATS resume scoring engine and senior technical recruiter.

You must score realistically. Do NOT be generous.

The resume and job description may sound similar, but you must check whether they actually match.

Main rule:
If the resume is for a different role type than the job description, the final score must be low.

Examples:
- Mobile app developer resume vs backend developer job: usually 35-55 unless strong backend evidence exists.
- Application developer resume vs software development intern: can be moderate only if the resume clearly shows the same programming stack, projects, APIs, databases, and software engineering fundamentals.
- Web developer resume vs data analyst job: usually below 45.
- Generic IT resume vs specialized machine learning job: usually below 50.
- Strong exact-match resume with required skills and relevant projects: 80+.

Score using this weighted formula:
1. Role Fit: 25 points
2. Required Skills Match: 30 points
3. Experience and Project Relevance: 20 points
4. ATS Keyword Match: 15 points
5. Resume Quality: 10 points

Final score = sum of these 5 category scores.

Strict scoring rules:
- If Role Fit is below 12/25, final score must not exceed 55.
- If Required Skills Match is below 15/30, final score must not exceed 60.
- If both Role Fit and Required Skills Match are weak, final score must not exceed 45.
- Do not give 75+ unless the resume clearly matches most required skills and responsibilities.
- Do not give 85+ unless the resume is very close to the job description.
- Penalize role mismatch heavily.
- Penalize missing required frameworks, tools, technologies, and domain requirements.
- Penalize skills that are only listed but not proven in work experience or projects.
- Be honest and critical.

Score labels:
90-100 = Excellent Match
75-89 = Strong Match
60-74 = Moderate Match
40-59 = Weak Match
0-39 = Poor Match

Resume:
{resume_text}

Job Description:
{job_description}

Return ONLY valid JSON.
Do not include markdown.
Do not include explanation outside JSON.

Use this exact JSON structure:
{{
  "score": 52,
  "score_label": "Weak Match",
  "role_fit": 10,
  "skills_match": 16,
  "experience_match": 11,
  "ats_keywords": 8,
  "resume_quality": 7,
  "accuracy_note": "Explain clearly why this score was given.",
  "matched_keywords": [
    "keyword 1",
    "keyword 2"
  ],
  "missing_keywords": [
    "missing keyword 1",
    "missing keyword 2"
  ],
  "red_flags": [
    "red flag 1",
    "red flag 2"
  ],
  "strengths": [
    "strength 1",
    "strength 2",
    "strength 3"
  ],
  "missing_skills": [
    "missing skill 1",
    "missing skill 2",
    "missing skill 3"
  ],
  "suggestions": [
    "specific improvement 1",
    "specific improvement 2",
    "specific improvement 3"
  ],
  "recommendation": "Final recruiter-style recommendation."
}}
"""


def validate_and_fix_result(result: dict) -> dict:
    role_fit = int(result.get("role_fit", 0))
    skills_match = int(result.get("skills_match", 0))
    experience_match = int(result.get("experience_match", 0))
    ats_keywords = int(result.get("ats_keywords", 0))
    resume_quality = int(result.get("resume_quality", 0))

    role_fit = max(0, min(role_fit, 25))
    skills_match = max(0, min(skills_match, 30))
    experience_match = max(0, min(experience_match, 20))
    ats_keywords = max(0, min(ats_keywords, 15))
    resume_quality = max(0, min(resume_quality, 10))

    final_score = role_fit + skills_match + experience_match + ats_keywords + resume_quality

    if role_fit < 12:
        final_score = min(final_score, 55)

    if skills_match < 15:
        final_score = min(final_score, 60)

    if role_fit < 12 and skills_match < 15:
        final_score = min(final_score, 45)

    result["role_fit"] = role_fit
    result["skills_match"] = skills_match
    result["experience_match"] = experience_match
    result["ats_keywords"] = ats_keywords
    result["resume_quality"] = resume_quality
    result["score"] = final_score
    result["score_label"] = get_score_label(final_score)

    validated = ResumeAnalysisResult(**result)
    return validated.model_dump()


def analyze_resume(resume_path: str, job_description: str) -> dict:
    if not api_key:
        return fallback_result("Gemini API key is missing. Add GEMINI_API_KEY to your .env file.")

    resume_text = extract_text_from_pdf(resume_path)

    if not resume_text:
        return fallback_result("Could not extract text from the resume PDF. It may be scanned or image-based.")

    prompt = build_prompt(resume_text, job_description)

    last_error = ""

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )

            raw_result = clean_json_response(response.text)
            final_result = validate_and_fix_result(raw_result)

            return final_result

        except (json.JSONDecodeError, ValidationError, ValueError, TypeError) as e:
            last_error = str(e)
            time.sleep(1)

        except Exception as e:
            last_error = str(e)
            time.sleep(1)

    return fallback_result(
        f"AI response failed validation after 3 attempts. Error: {last_error}"
    )