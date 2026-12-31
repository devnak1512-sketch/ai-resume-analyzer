# AI Resume Analyzer

A FastAPI web application that analyzes resumes against skills and job requirements.

## Project Structure
- `app.py` — FastAPI entry point
- `analyzer.py` — Resume analysis logic
- `skills_db.py` — Skills reference data
- `templates/index.html` — Web UI template
- `requirements.txt` — Python dependencies

## Run Locally
```bash
uvicorn app:app --reload
