import io
import re
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pypdf import PdfReader
from docx import Document

app = FastAPI(title="AI Resume Analyzer")
templates = Jinja2Templates(directory="templates")

# In-memory cache for the active resume across sequential JD comparisons
SAVED_RESUME = {"filename": None, "text": "", "skills": set()}

SKILL_CATEGORIES = {
    "Programming Languages": [
        "python", "java", "c", "c++", "javascript", "typescript", "sql",
    ],
    "Backend & Web": [
        "fastapi", "flask", "django", "html", "css", "react", "node.js", "rest api",
    ],
    "Databases": [
        "postgresql", "mysql", "mongodb", "redis", "sqlite",
    ],
    "Cloud & DevOps": [
        "git", "docker", "kubernetes", "aws", "azure", "gcp", "linux", "ci/cd",
    ],
    "Data & AI": [
        "machine learning", "scikit-learn", "spacy", "pandas", "numpy", "nlp",
    ],
    "Electronics & Embedded": [
        "embedded c", "arduino", "esp32", "stm32", "rtos", "verilog", "fpga", "pcb",
    ],
}

ALL_SKILLS = [s for group in SKILL_CATEGORIES.values() for s in group]


def extract_text(filename: str, content: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if name.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs)
    return content.decode("utf-8", errors="ignore")


def extract_skills(text: str) -> set[str]:
    lower = text.lower()
    found = set()
    for skill in ALL_SKILLS:
        pattern = r"(?<!\w)" + re.escape(skill) + r"(?!\w)"
        if re.search(pattern, lower):
            found.add(skill)
    return found


def group_by_category(skills_set: set[str]) -> dict[str, list[str]]:
    grouped = {}
    for category, items in SKILL_CATEGORIES.items():
        matched = sorted(s for s in items if s in skills_set)
        if matched:
            grouped[category] = matched
    return grouped


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"saved_filename": SAVED_RESUME["filename"]},
    )


@app.post("/clear")
async def clear_resume():
    SAVED_RESUME["filename"] = None
    SAVED_RESUME["text"] = ""
    SAVED_RESUME["skills"] = set()
    return RedirectResponse(url="/", status_code=303)


@app.post("/analyze", response_class=HTMLResponse)
async def analyze(
    request: Request,
    job_description: str = Form(...),
    resume: UploadFile = File(None),
):
    if resume and resume.filename:
        content = await resume.read()
        resume_text = extract_text(resume.filename, content).strip()
        if not resume_text:
            return templates.TemplateResponse(
                request=request,
                name="index.html",
                context={
                    "saved_filename": SAVED_RESUME["filename"],
                    "error": "Could not extract text from the uploaded file. Please try another .txt, .pdf, or .docx file.",
                },
            )
        SAVED_RESUME["filename"] = resume.filename
        SAVED_RESUME["text"] = resume_text
        SAVED_RESUME["skills"] = extract_skills(resume_text)

    if not SAVED_RESUME["filename"]:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"error": "Please upload a resume file (.txt, .pdf, or .docx) first."},
        )

    jd_skills = extract_skills(job_description)
    resume_skills = SAVED_RESUME["skills"]

    matched_set = jd_skills & resume_skills
    missing_set = jd_skills - resume_skills

    if jd_skills:
        score = round((len(matched_set) / len(jd_skills)) * 100, 1)
    else:
        score = 0.0

    # Category-level breakdown for JD skills
    category_breakdown = []
    for category, items in SKILL_CATEGORIES.items():
        jd_in_cat = [s for s in items if s in jd_skills]
        if jd_in_cat:
            matched_in_cat = sorted(s for s in jd_in_cat if s in resume_skills)
            missing_in_cat = sorted(s for s in jd_in_cat if s not in resume_skills)
            pct = round((len(matched_in_cat) / len(jd_in_cat)) * 100, 1)
            category_breakdown.append({
                "category": category,
                "matched_count": len(matched_in_cat),
                "total_count": len(jd_in_cat),
                "pct": pct,
                "matched": matched_in_cat,
                "missing": missing_in_cat,
            })

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "saved_filename": SAVED_RESUME["filename"],
            "result": {
                "filename": SAVED_RESUME["filename"],
                "chars": len(SAVED_RESUME["text"]),
                "score": score,
                "matched_count": len(matched_set),
                "jd_count": len(jd_skills),
                "matched_by_cat": group_by_category(matched_set),
                "missing_by_cat": group_by_category(missing_set),
                "category_breakdown": category_breakdown,
            },
        },
    )