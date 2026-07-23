import os
import json
import uuid
from io import BytesIO

from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

from analyzer import analyze_resume
from database import SessionLocal, ResumeAnalysis, create_tables


app = FastAPI()

UPLOAD_FOLDER = "uploads"
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

create_tables()

app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


def validate_resume_file(resume: UploadFile):
    if not resume.filename:
        return "No file selected."

    if not resume.filename.lower().endswith(".pdf"):
        return "Only PDF files are allowed."

    if resume.content_type not in ["application/pdf", "application/octet-stream"]:
        return "Invalid file type. Please upload a PDF file."

    return None


def get_default_result(analysis_result=""):
    return {
        "score": 0,
        "score_label": "Error",
        "role_fit": 0,
        "skills_match": 0,
        "experience_match": 0,
        "ats_keywords": 0,
        "resume_quality": 0,
        "accuracy_note": "Could not load analysis result.",
        "matched_keywords": [],
        "missing_keywords": [],
        "red_flags": [],
        "strengths": [],
        "missing_skills": [],
        "suggestions": [],
        "recommendation": analysis_result
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    db = SessionLocal()

    analyses = (
        db.query(ResumeAnalysis)
        .order_by(ResumeAnalysis.created_at.desc())
        .limit(5)
        .all()
    )

    db.close()

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "analyses": analyses,
            "error": None
        }
    )


@app.get("/history", response_class=HTMLResponse)
def history_page(request: Request):
    db = SessionLocal()

    analyses = (
        db.query(ResumeAnalysis)
        .order_by(ResumeAnalysis.created_at.desc())
        .all()
    )

    db.close()

    history_items = []

    for item in analyses:
        try:
            result = json.loads(item.analysis_result)
        except Exception:
            result = get_default_result(item.analysis_result)

        history_items.append({
            "id": item.id,
            "filename": item.filename,
            "created_at": item.created_at,
            "score": result.get("score", 0),
            "score_label": result.get("score_label", "Unknown")
        })

    return templates.TemplateResponse(
        request,
        "history.html",
        {
            "history_items": history_items
        }
    )


@app.post("/delete/{analysis_id}")
def delete_report(analysis_id: int):
    db = SessionLocal()

    analysis = (
        db.query(ResumeAnalysis)
        .filter(ResumeAnalysis.id == analysis_id)
        .first()
    )

    if analysis:
        file_path = os.path.join(UPLOAD_FOLDER, analysis.filename)

        if os.path.exists(file_path):
            os.remove(file_path)

        db.delete(analysis)
        db.commit()

    db.close()

    return RedirectResponse(
        url="/history",
        status_code=303
    )


@app.get("/analyze")
def analyze_get():
    return RedirectResponse(url="/")


@app.post("/analyze", response_class=HTMLResponse)
async def analyze(
    request: Request,
    resume: UploadFile = File(...),
    job_description: str = Form(...)
):
    validation_error = validate_resume_file(resume)

    db = SessionLocal()

    analyses = (
        db.query(ResumeAnalysis)
        .order_by(ResumeAnalysis.created_at.desc())
        .limit(5)
        .all()
    )

    db.close()

    if validation_error:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "analyses": analyses,
                "error": validation_error
            }
        )

    file_content = await resume.read()

    if len(file_content) == 0:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "analyses": analyses,
                "error": "The uploaded file is empty."
            }
        )

    if len(file_content) > MAX_FILE_SIZE:
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "analyses": analyses,
                "error": "File is too large. Please upload a PDF smaller than 5 MB."
            }
        )

    original_filename = resume.filename
    safe_filename = f"{uuid.uuid4()}_{original_filename}"
    file_path = os.path.join(UPLOAD_FOLDER, safe_filename)

    with open(file_path, "wb") as buffer:
        buffer.write(file_content)

    result = analyze_resume(file_path, job_description)

    db = SessionLocal()

    new_analysis = ResumeAnalysis(
        filename=safe_filename,
        job_description=job_description,
        analysis_result=json.dumps(result)
    )

    db.add(new_analysis)
    db.commit()
    db.refresh(new_analysis)

    analysis_id = new_analysis.id

    db.close()

    return RedirectResponse(
        url=f"/report/{analysis_id}",
        status_code=303
    )


@app.get("/report/{analysis_id}", response_class=HTMLResponse)
def report_page(request: Request, analysis_id: int):
    db = SessionLocal()

    analysis = (
        db.query(ResumeAnalysis)
        .filter(ResumeAnalysis.id == analysis_id)
        .first()
    )

    db.close()

    if not analysis:
        return RedirectResponse(url="/")

    try:
        result = json.loads(analysis.analysis_result)
    except Exception:
        result = get_default_result(analysis.analysis_result)

    return templates.TemplateResponse(
        request,
        "report.html",
        {
            "analysis": analysis,
            "result": result
        }
    )


@app.get("/download/{analysis_id}")
def download_report(analysis_id: int):
    db = SessionLocal()

    analysis = (
        db.query(ResumeAnalysis)
        .filter(ResumeAnalysis.id == analysis_id)
        .first()
    )

    db.close()

    if not analysis:
        return RedirectResponse(url="/")

    try:
        result = json.loads(analysis.analysis_result)
    except Exception:
        result = get_default_result(analysis.analysis_result)

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()
    story = []

    title_style = styles["Title"]
    heading_style = styles["Heading2"]
    normal_style = styles["BodyText"]

    story.append(Paragraph("AI Resume Analysis Report", title_style))
    story.append(Spacer(1, 16))

    story.append(Paragraph(f"<b>Resume File:</b> {analysis.filename}", normal_style))
    story.append(Paragraph(f"<b>Date:</b> {analysis.created_at}", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Overall Score", heading_style))
    story.append(
        Paragraph(
            f"{result.get('score', 0)}/100 - {result.get('score_label', '')}",
            normal_style
        )
    )
    story.append(Spacer(1, 14))

    story.append(Paragraph("Score Breakdown", heading_style))
    story.append(Paragraph(f"Role Fit: {result.get('role_fit', 0)}/25", normal_style))
    story.append(Paragraph(f"Required Skills Match: {result.get('skills_match', 0)}/30", normal_style))
    story.append(Paragraph(f"Experience Match: {result.get('experience_match', 0)}/20", normal_style))
    story.append(Paragraph(f"ATS Keywords: {result.get('ats_keywords', 0)}/15", normal_style))
    story.append(Paragraph(f"Resume Quality: {result.get('resume_quality', 0)}/10", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Accuracy Note", heading_style))
    story.append(Paragraph(result.get("accuracy_note", ""), normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Matched Keywords", heading_style))
    for keyword in result.get("matched_keywords", []):
        story.append(Paragraph(f"• {keyword}", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Missing Keywords", heading_style))
    for keyword in result.get("missing_keywords", []):
        story.append(Paragraph(f"• {keyword}", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Major Red Flags", heading_style))
    for flag in result.get("red_flags", []):
        story.append(Paragraph(f"• {flag}", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Key Strengths", heading_style))
    for strength in result.get("strengths", []):
        story.append(Paragraph(f"• {strength}", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Missing Skills / Gaps", heading_style))
    for skill in result.get("missing_skills", []):
        story.append(Paragraph(f"• {skill}", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Suggestions to Improve", heading_style))
    for suggestion in result.get("suggestions", []):
        story.append(Paragraph(f"• {suggestion}", normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Final Recommendation", heading_style))
    story.append(Paragraph(result.get("recommendation", ""), normal_style))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Job Description Used", heading_style))
    story.append(Paragraph(analysis.job_description, normal_style))

    doc.build(story)

    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=resume_analysis_{analysis_id}.pdf"
        }
    )