# AI Resume Analyzer

An AI-assisted resume review application that compares a PDF resume with a target job description and produces a structured report. The application uses Google's Gemini API to evaluate role fit, skills alignment, experience relevance, ATS keywords, and resume quality.

## Features
- Upload a PDF resume and provide a target job description.
- Extract text from PDF documents.
- Generate a structured AI assessment with a weighted score.
- Review matched and missing keywords, strengths, gaps, and improvement suggestions.
- Save analysis history in a local SQLite database.
- Open previous reports and download a PDF summary.
- Validate uploaded file extension, content type, and file size.

## Tech Stack
- Python
- FastAPI and Uvicorn
- Google Gemini API (google-genai)
- Pydantic
- PyPDF
- SQLAlchemy and SQLite
- Jinja2, HTML, and CSS
- ReportLab

## How the Scoring Works

| Category | Maximum points |
|---|---:|
| Role fit | 25 |
| Required skills match | 30 |
| Experience and project relevance | 20 |
| ATS keyword match | 15 |
| Resume quality | 10 |
| **Total** | **100** |

The application validates the returned structure and recalculates the total from the category scores. The result is an AI-generated assessment, not a guarantee of ATS performance or hiring outcomes.

## Getting Started

### Prerequisites
- Python 3.10+
- A Google Gemini API key

### 1. Clone the repository
```bash
git clone https://github.com/jeet1128/ai-resume-analyzer.git
cd ai-resume-analyzer
```

### 2. Create and activate a virtual environment

Windows (Command Prompt):
```bat
python -m venv venv
venv\Scripts\activate
```

macOS / Linux:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure the API key
Create a .env file in the project root:
```env
GEMINI_API_KEY=your_gemini_api_key
```
Never commit your real API key or any file containing credentials.

### 5. Start the application
```bash
uvicorn main:app --reload
```
Open http://127.0.0.1:8000 in your browser.

## Project Structure
```text
ai-resume-analyzer/
├── analyzer.py       # PDF extraction, Gemini prompt, scoring and validation
├── database.py       # SQLAlchemy models and SQLite setup
├── main.py           # FastAPI routes and report generation
├── requirements.txt
├── static/           # CSS and static assets
└── templates/        # Jinja2 HTML pages
```

## Privacy and Security Notes
- Resume documents can contain sensitive personal information. Use sample or redacted resumes when testing or demonstrating the project.
- The current implementation stores uploaded files and analysis history locally. Do not deploy it for public use without adding authentication, per-user access controls, retention/deletion controls, and secure storage.
- Keep API keys in environment variables. Do not expose them in source code, screenshots, logs, or client-side assets.
- Treat AI-generated scores and recommendations as advisory; review the underlying resume and job description yourself.

## Known Limitations
- PDF text extraction may not work reliably for scanned or image-only PDFs.
- The current local database is SQLite.
- The scoring output depends on the AI model and the quality of the supplied resume and job description.
- The application is a portfolio project and has not been presented as a production hiring system.

## Roadmap
- Add automated tests for routes, parsing, scoring validation, and database operations.
- Add secure authentication and per-user analysis history.
- Add upload retention and deletion controls.
- Improve error handling and observability.
- Add Docker support and a CI pipeline.
- Add deployment documentation and a safe public demo using synthetic resumes.

## Author
**Jeet Makwana** — [GitHub](https://github.com/jeet1128)
