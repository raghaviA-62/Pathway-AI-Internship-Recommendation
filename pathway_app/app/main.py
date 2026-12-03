import base64, hashlib, hmac, json, os, re, secrets, time, uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path as FSPath
from typing import Generator

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from dotenv import load_dotenv
from sqlalchemy import select, text, func, update
from sqlalchemy.orm import Session

ROOT = FSPath(__file__).parent.parent
load_dotenv(ROOT / ".env")

from .database import Base, SessionLocal, engine
from .models import Application, AssistantDocument, ConversationMessage, GeneratedAsset, Internship, KnowledgeChunk, Match, Resume, Student
from .resume_parser_utils import ResumeFormatError, ResumeReadError, extract_resume_text
from .ats_checker import check_resume_ats
from .regex_parser import parse_resume_text as parse_resume_regex
from .llm_parser import parse_resume_text as parse_resume_llm, LLMParserConfigurationError, LLMParserRequestError
from .hybrid_parser import parse_resume_text as parse_resume_hybrid
from .career_agent import build_local_response, generate_ai_response, llm_is_configured, CareerLLMError

app = FastAPI(title="Pathway Career Companion", version="1.0.0", description="Internship matching and interview preparation")
BASE = FSPath(__file__).parent
STATIC = BASE / "static"
UPLOADS = BASE / "uploads"
UPLOADS.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
JWT_SECRET = os.getenv("JWT_SECRET", "development-only-change-this-secret")
BEARER = HTTPBearer(auto_error=False)

SKILL_BANK = ["python", "javascript", "typescript", "java", "sql", "postgresql", "react", "fastapi", "figma", "prototyping", "user research", "usability testing", "design systems", "html", "css", "data analysis", "machine learning", "communication", "project management", "product thinking", "wireframing", "accessibility", "git", "docker", "writing", "interviewing", "data visualization", "pytorch", "tensorflow", "deep learning", "natural language processing", "large language models", "data engineering", "cybersecurity", "linux", "kubernetes", "aws", "algorithms", "c++", "testing", "selenium", "networking", "troubleshooting", "kotlin", "swift", "flutter", "node.js", "mysql", "spring boot", "information technology", "c"]
SEED_JOBS = [
 ("Product Design Intern","Notion","Remote","Remote","12 weeks","Help shape thoughtful workflows and product experiences. Collaborate with design, research, and engineering.",["figma","prototyping","product thinking","user research","communication"]),
 ("UX Research Intern","Spotify","New York, NY","Hybrid","10 weeks","Support listener research through interviews, usability studies, and synthesis of findings.",["user research","usability testing","interviewing","communication","data analysis"]),
 ("Design Systems Intern","Figma","San Francisco, CA","Hybrid","12 weeks","Contribute accessible components, documentation, and design patterns for collaborative products.",["figma","design systems","accessibility","html","css"]),
 ("Backend Engineering Intern","Stripe","Remote","Remote","12 weeks","Build reliable APIs and internal tools with an experienced infrastructure team.",["python","fastapi","sql","postgresql","git"]),
 ("Data Science Intern","Duolingo","Pittsburgh, PA","Hybrid","12 weeks","Explore learner data and communicate product insights using analysis and experimentation.",["python","sql","data analysis","machine learning","data visualization"]),
 ("Frontend Developer Intern","Linear","Remote","Remote","10 weeks","Build fast, accessible product interfaces with a small product engineering team.",["javascript","typescript","react","html","css","accessibility"]),
 ("Product Management Intern","Canva","Sydney, AU","Hybrid","12 weeks","Help define user problems, coordinate experiments, and communicate product priorities.",["product thinking","communication","data analysis","project management","writing"]),
 ("Technical Content Intern","GitHub","Remote","Remote","12 weeks","Create clear developer guides and tutorials for open source workflows.",["writing","git","communication","javascript","python"]),
 ("AI / Machine Learning Intern","Northstar AI","Remote","Remote","12 weeks","Prototype machine learning features, evaluate model quality, and build reliable data workflows with the applied AI team.",["python","machine learning","deep learning","pytorch","data analysis","git"]),
 ("NLP and LLM Intern","Brightmind Labs","Remote","Hybrid","12 weeks","Explore language model applications, retrieval techniques, and evaluation for useful AI products.",["python","natural language processing","large language models","machine learning","sql","git"]),
 ("AI Research Intern","Vertex Research","Boston, MA","Hybrid","12 weeks","Support experiments in deep learning, read research papers, and communicate results through reproducible notebooks.",["python","deep learning","pytorch","machine learning","data analysis"]),
 ("Data Engineering Intern","Northstar Data","Remote","Remote","10 weeks","Build data pipelines and analytics foundations using Python, SQL, and cloud-native tools.",["python","sql","data engineering","postgresql","docker","git"]),
 ("Cybersecurity Intern","Cedar Security","Austin, TX","Hybrid","12 weeks","Help assess application security, investigate vulnerabilities, and automate defensive engineering workflows.",["python","cybersecurity","linux","sql","git"]),
 ("Cloud and DevOps Intern","Northstar Cloud","Remote","Remote","12 weeks","Improve deployment automation, container workflows, and cloud infrastructure reliability.",["python","docker","kubernetes","aws","linux","git"]),
 ("Software Engineering Intern","Cedar Systems","Seattle, WA","Hybrid","12 weeks","Build and test product features, solve algorithmic problems, and contribute to collaborative software projects.",["python","java","algorithms","sql","git","c++"]),
 ("Computer Science Intern","Open Field Technology","Remote","Hybrid","10 weeks","Work with a cross-functional engineering team on application features, testing, and core computer science problems.",["python","javascript","algorithms","java","sql","git"]),
 ("IT Support and Systems Intern","Maple IT Services","Remote","Hybrid","10 weeks","Support internal users, document technical fixes, and help maintain reliable operating systems and networks.",["linux","networking","troubleshooting","python","cybersecurity"]),
 ("QA Automation Intern","Northstar Quality","Remote","Remote","12 weeks","Create automated tests, improve release confidence, and collaborate with developers to reproduce and resolve bugs.",["python","testing","selenium","javascript","git"]),
 ("Mobile App Developer Intern","Cedar Mobile","Remote","Hybrid","12 weeks","Build and test mobile app features with an engineering team focused on accessible user experiences.",["java","kotlin","swift","flutter","git"]),
 ("Database Engineering Intern","Northstar Data","Remote","Remote","12 weeks","Help maintain relational databases, improve query performance, and support dependable data services.",["sql","postgresql","mysql","python","data engineering"]),
 ("Network Engineering Intern","Maple Networks","Toronto, CA","Hybrid","12 weeks","Assist with network monitoring, systems automation, and secure connectivity across development environments.",["networking","linux","cybersecurity","python","troubleshooting"]),
 ("Full-Stack Developer Intern","Cedar Web","Remote","Remote","12 weeks","Deliver web features across frontend and backend services using modern JavaScript tools and relational data.",["javascript","react","node.js","sql","git"]),
 ("Embedded Systems Intern","Northstar Devices","Austin, TX","On-site","12 weeks","Prototype firmware features and test software that interacts with connected hardware.",["c","c++","linux","algorithms","git"]),
 ("Systems Programming Intern","Open Field Systems","Remote","Hybrid","12 weeks","Contribute to performance-focused software and tooling while learning core operating system concepts.",["c++","linux","algorithms","python","git"]),
]

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")

def make_token(student_id: int) -> str:
    head = b64(b'{"alg":"HS256","typ":"JWT"}')
    body = b64(json.dumps({"sub": str(student_id), "exp": int(time.time()) + 86400}).encode())
    signature = b64(hmac.new(JWT_SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{signature}"

def read_token(token: str) -> int:
    try:
        head, body, signature = token.split(".")
        wanted = b64(hmac.new(JWT_SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, wanted): raise ValueError()
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload["exp"] < time.time(): raise ValueError()
        return int(payload["sub"])
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.") from exc

def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    return f"{salt.hex()}:{digest.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split(":", 1)
        return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex)).split(":",1)[1], digest_hex)
    except (ValueError, TypeError): return False

def current_student(credentials: HTTPAuthorizationCredentials | None = Depends(BEARER), db: Session = Depends(get_db)) -> Student:
    if not credentials: raise HTTPException(status_code=401, detail="Sign in to continue.")
    student = db.get(Student, read_token(credentials.credentials))
    if not student: raise HTTPException(status_code=401, detail="Account not found.")
    return student

def skill_list(db: Session, student: Student) -> list[str]:
    skills = set(str(x).lower() for x in (student.profile or {}).get("skills", []))
    resume = db.scalar(select(Resume).where(Resume.student_id == student.id).order_by(Resume.id.desc()))
    if resume: skills.update(resume.skills or [])
    return sorted(skills)

def matched_skills(student_skills: list[str], requirements: list[str]) -> list[str]:
    have = {x.lower() for x in student_skills}
    return [r for r in requirements if r.lower() in have]

def serialize_job(job: Internship, skills: list[str], score: int | None = None) -> dict:
    matched = matched_skills(skills, job.requirements or [])
    missing = [x for x in (job.requirements or []) if x.lower() not in {s.lower() for s in skills}]
    return {"id":job.id,"title":job.title,"company":job.company,"location":job.location,"work_mode":job.work_mode,"duration":job.duration,"description":job.description,"requirements":job.requirements or [],"matched_skills":matched,"missing_skills":missing,"score":score}

def score_job(job: Internship, skills: list[str], student: Student) -> int:
    req = [x.lower() for x in (job.requirements or [])]
    have = {x.lower() for x in skills}
    overlap = len(set(req) & have) / max(1,len(set(req)))
    bonus = 0.12 if student.major and any(w in student.major.lower() for w in job.title.lower().split()) else 0
    profile = student.profile or {}
    goal = str(profile.get("interests", "")).lower()
    goal_bonus = 0.1 if goal and any(w in goal for w in job.title.lower().split()) else 0
    target_roles = profile.get("target_roles", [])
    if isinstance(target_roles, str):
        target_roles = [role.strip() for role in target_roles.split(",") if role.strip()]
    normalized_title = job.title.lower()
    target_bonus = 8 if any(role.lower() in normalized_title or normalized_title in role.lower() for role in target_roles) else 0
    return max(25, min(99, round(30 + overlap * 58 + bonus * 100 + goal_bonus * 100 + target_bonus)))

def extract_skills(text_value: str) -> list[str]:
    low = text_value.lower()
    return [skill for skill in SKILL_BANK if re.search(r"(?<![a-z0-9+#])"+re.escape(skill)+r"(?![a-z0-9+#])", low)]

def extract_resume_profile(text_value: str, skills: list[str]) -> dict:
    """Extract high-confidence resume fields for profile autofill."""
    lines = [re.sub(r"\s+", " ", line).strip(" |•·-") for line in text_value.splitlines()]
    lines = [line for line in lines if line]
    result = {}

    # Most resumes start with the person's name. Avoid treating contact lines or headings as names.
    for line in lines[:6]:
        words = line.split()
        if (1 < len(words) <= 5 and "@" not in line and not re.search(r"\d", line)
                and not re.search(r"resume|curriculum vitae|portfolio|linkedin|github", line, re.I)
                and re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", line)):
            result["full_name"] = line.title()
            break

    # The account email is the login identity and is intentionally not changed from a resume.

    for line in lines:
        if re.search(r"\b(university|college|institute|school)\b", line, re.I) and len(line) < 140:
            if not re.search(r"education|schooling", line, re.I):
                result["university"] = line
                break

    major_match = re.search(
        r"(?:bachelor(?:'s)?|master(?:'s)?|b\.?s\.?|b\.?a\.?|m\.?s\.?|m\.?a\.?|b\.?tech|m\.?tech|b\.?e\.?|m\.?e\.?)[^\n]{0,50}?\b(?:in|of)\s+([A-Z][A-Za-z &/-]{2,50})",
        text_value,
        re.I,
    )
    if major_match:
        result["major"] = re.split(r"[,;|]", major_match.group(1))[0].strip(" .")
    else:
        for line in lines:
            field = re.search(r"(?:major|field of study|specialization)\s*[:—-]\s*([^,;|]{3,70})", line, re.I)
            if field:
                result["major"] = field.group(1).strip()
                break

    grad_match = re.search(
        r"(?:expected\s+(?:graduation|completion)|graduat(?:ion|e)\s+(?:year|date)?|class\s+of)\D{0,24}(20\d{2})",
        text_value,
        re.I,
    )
    if grad_match:
        result["graduation_year"] = grad_match.group(1)

    location_match = re.search(r"(?:location|based in|address)\s*[:—-]\s*([^\n|]{2,70})", text_value, re.I)
    if location_match:
        result["location"] = location_match.group(1).strip(" ,")
    else:
        for line in lines[:5]:
            if "@" in line:
                candidate = re.split(r"[|•·]", line)[0].strip(" ,")
                if "," in candidate and len(candidate) <= 70 and not re.search(r"\\d", candidate):
                    result["location"] = candidate
                    break

    mode_match = re.search(r"(?:work preference|preferred work mode|work mode)\s*[:—-]\s*(remote|hybrid|on[ -]?site)", text_value, re.I)
    if mode_match:
        mode = mode_match.group(1).lower()
        result["work_mode"] = "On-site" if mode.startswith("on") else mode.title()

    # Skills provide editable interest suggestions when a resume has no explicit interests section.
    interests_match = re.search(r"(?:career\s+interests|interests)\s*[:—-]\s*([^\n]{2,120})", text_value, re.I)
    if interests_match:
        result["interests"] = interests_match.group(1).strip()
    if skills:
        result["skills"] = skills
    return result

class SignupIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    university: str = ""
    major: str = ""
class LoginIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
class ProfileIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=160)
    university: str | None = Field(default=None, max_length=200)
    major: str | None = Field(default=None, max_length=160)
    interests: str | None = None
    location: str | None = None
    work_mode: str | None = None
    skills: list[str] | None = None
    graduation_year: str | None = None
    target_roles: list[str] | None = None
class ApplicationIn(BaseModel):
    internship_id: int
    status: str = "saved"
    notes: str | None = None
class ApplicationUpdate(BaseModel):
    status: str | None = None
    notes: str | None = None
class MaterialIn(BaseModel):
    internship_id: int
    kind: str = "cover_letter"
class AssistantIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    document_id: int | None = None
    internship_id: int | None = None
    use_ai_context: bool = False

@app.on_event("startup")
def initialize_database():
    Base.metadata.create_all(bind=engine)
    # Additive upgrades for databases created by an earlier Pathway prototype.
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE students ADD COLUMN IF NOT EXISTS password_hash VARCHAR(300)"))
        connection.execute(text("ALTER TABLE resumes ADD COLUMN IF NOT EXISTS file_path VARCHAR(500)"))
        connection.execute(text("ALTER TABLE resumes ADD COLUMN IF NOT EXISTS parsed_data JSON NOT NULL DEFAULT '{}'::json"))
        connection.execute(text("ALTER TABLE conversation_messages ADD COLUMN IF NOT EXISTS structured_data JSON NOT NULL DEFAULT '{}'::json"))
        connection.execute(text("ALTER TABLE resumes ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT now()"))
        connection.execute(text("ALTER TABLE internships ADD COLUMN IF NOT EXISTS work_mode VARCHAR(30) DEFAULT 'Hybrid'"))
        connection.execute(text("ALTER TABLE internships ADD COLUMN IF NOT EXISTS duration VARCHAR(80) DEFAULT '12 weeks'"))
        connection.execute(text("ALTER TABLE internships ADD COLUMN IF NOT EXISTS source_url TEXT"))
        connection.execute(text("ALTER TABLE applications ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT now()"))
    with SessionLocal() as db:
        # Seed new sample roles additively so existing installations receive catalog updates.
        existing_jobs = {(title.lower(), company.lower()) for title, company in db.execute(select(Internship.title, Internship.company)).all()}
        for title, company, location, mode, duration, description, requirements in SEED_JOBS:
            if (title.lower(), company.lower()) not in existing_jobs:
                db.add(Internship(title=title,company=company,location=location,work_mode=mode,duration=duration,description=description,requirements=requirements))
        db.commit()

        # Add a searchable knowledge chunk for every internship that does not have one yet.
        indexed_ids = set(db.scalars(select(KnowledgeChunk.internship_id)).all())
        for job in db.scalars(select(Internship)).all():
            if job.id in indexed_ids:
                continue
            content=f"{job.title} at {job.company}. {job.location or ''}. {job.work_mode}. {job.description} Skills and requirements: {', '.join(job.requirements or [])}."
            chunk=KnowledgeChunk(internship_id=job.id,content=content)
            db.add(chunk); db.flush()
            db.execute(update(KnowledgeChunk).where(KnowledgeChunk.id==chunk.id).values(search_vector=func.to_tsvector("english",content)))
        db.commit()

@app.get("/", include_in_schema=False)
def homepage(): return FileResponse(STATIC / "index.html")
@app.get("/login", include_in_schema=False)
@app.get("/signup", include_in_schema=False)
def auth_page(): return FileResponse(STATIC / "auth.html")
@app.get("/dashboard", include_in_schema=False)
def dashboard(): return FileResponse(STATIC / "dashboard.html")
@app.get("/opportunities", include_in_schema=False)
def opportunities_page(): return RedirectResponse("/dashboard#matches", status_code=307)

@app.get("/api/health", tags=["System"])
def health(): return {"status":"ok","service":"pathway-api"}
@app.get("/api/health/database", tags=["System"])
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1")); return {"status":"ok","database":"postgresql"}

@app.get("/api/modules", tags=["Architecture"])
def architecture_modules():
    return {"modules":["Student profile and resume management","Resume parsing and skill extraction","Internship knowledge base and RAG indexing","Job-resume matching and compatibility scoring","Skill gap analysis and recommendations","Resume and cover letter customization","Interview preparation and question generation","Application tracking and management","Conversational career assistant"]}

@app.get("/api/knowledge/search", tags=["Internship Knowledge Base"])
def search_knowledge(q: str = Query(min_length=2), db: Session = Depends(get_db)):
    tsq=func.plainto_tsquery("english",q)
    rows=db.execute(select(KnowledgeChunk,Internship).join(Internship,KnowledgeChunk.internship_id==Internship.id).where(KnowledgeChunk.search_vector.op("@@")(tsq)).order_by(func.ts_rank(KnowledgeChunk.search_vector,tsq).desc()).limit(8)).all()
    return [{"internship_id":job.id,"title":job.title,"company":job.company,"content":chunk.content} for chunk,job in rows]

@app.post("/api/auth/signup", tags=["Authentication"])
def signup(data: SignupIn, db: Session = Depends(get_db)):
    email = str(data.email).lower()
    if db.scalar(select(Student).where(Student.email == email)): raise HTTPException(409,"An account with this email already exists.")
    student = Student(full_name=data.full_name,email=email,password_hash=hash_password(data.password),university=data.university or None,major=data.major or None,profile={"skills":[]})
    db.add(student); db.commit(); db.refresh(student)
    return {"access_token":make_token(student.id),"token_type":"bearer","student":{"id":student.id,"full_name":student.full_name,"email":student.email}}
@app.post("/api/auth/login", tags=["Authentication"])
def login(data: LoginIn, db: Session = Depends(get_db)):
    candidates = db.scalars(select(Student).where(func.lower(Student.full_name) == data.name.strip().lower())).all()
    student = next((candidate for candidate in candidates if verify_password(data.password, candidate.password_hash)), None)
    if not student: raise HTTPException(401,"Name or password is incorrect. If you are new, choose Get started to create an account.")
    return {"access_token":make_token(student.id),"token_type":"bearer","student":{"id":student.id,"full_name":student.full_name,"email":student.email}}
@app.get("/api/me", tags=["Student Profile"] )
def get_profile(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    resumes=db.scalars(select(Resume).where(Resume.student_id==student.id).order_by(Resume.id.desc())).all()
    return {"id":student.id,"full_name":student.full_name,"email":student.email,"university":student.university or "","major":student.major or "","profile":student.profile or {},"skills":skill_list(db,student),"resumes":[{"id":r.id,"filename":r.filename,"skills":r.skills,"created_at":r.created_at.isoformat() if r.created_at else None} for r in resumes]}
@app.put("/api/me", tags=["Student Profile"] )
def update_profile(data: ProfileIn, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    values=data.model_dump(exclude_unset=True); profile=dict(student.profile or {})
    for key,value in values.items():
        if key in ("full_name","university","major"): setattr(student,key,value)
        else: profile[key]=value
    student.profile=profile; db.commit(); return get_profile(student,db)

@app.post("/api/resumes", tags=["Resume Parsing"] )
def upload_resume(
    file: UploadFile = File(...),
    parser: str = Form(default="regex"),
    student: Student = Depends(current_student),
    db: Session = Depends(get_db),
):
    filename = FSPath(file.filename or "resume").name
    content = file.file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "Resume must be under 10 MB.")
    try:
        extracted = extract_resume_text(filename, content)
    except ResumeFormatError as exc:
        raise HTTPException(415, str(exc)) from exc
    except ResumeReadError as exc:
        raise HTTPException(400, str(exc)) from exc

    if parser not in {"regex", "llm", "hybrid"}:
        raise HTTPException(422, "Choose regex, llm, or hybrid parsing.")
    try:
        if parser == "regex":
            parsed_data = parse_resume_regex(extracted)
            parsed_data["parser_metadata"] = {"approach": "regex", "llm_used": False, "fallback_reason": None}
        elif parser == "llm":
            parsed_data = parse_resume_llm(extracted)
            parsed_data["parser_metadata"] = {"approach": "llm", "llm_used": True, "fallback_reason": None}
        else:
            parsed_data = parse_resume_hybrid(extracted)
    except LLMParserConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except LLMParserRequestError as exc:
        raise HTTPException(502, str(exc)) from exc

    if not extracted:
        parsed_data["warnings"] = ["No selectable text was found. This may be a scanned image; use a text-based PDF or DOCX."]
    skills = parsed_data.get("technical_skills", [])
    profile_suggestions = extract_resume_profile(extracted, skills)
    ats_report = check_resume_ats(parsed_data, extracted, filename)
    parsed_data["ats_readiness"] = ats_report
    folder = UPLOADS / str(student.id)
    folder.mkdir(parents=True, exist_ok=True)
    suffix = FSPath(filename).suffix.lower()
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    file_path = folder / stored_name
    file_path.write_bytes(content)
    resume = Resume(
        student_id=student.id,
        filename=filename,
        file_path=str(file_path),
        extracted_text=extracted,
        skills=skills,
        parsed_data=parsed_data,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return {
        "id": resume.id,
        "filename": resume.filename,
        "skills": skills,
        "profile_suggestions": profile_suggestions,
        "parsed_data": parsed_data,
        "ats_readiness": ats_report,
        "text_characters": len(extracted),
    }
@app.get("/api/resumes", tags=["Resume Parsing"] )
def list_resumes(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    rows=db.scalars(select(Resume).where(Resume.student_id==student.id).order_by(Resume.id.desc())).all()
    return [{"id":r.id,"filename":r.filename,"skills":r.skills or [],"parsed_data":r.parsed_data or {},"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]

@app.get("/api/resumes/ats-check", tags=["Resume Parsing"])
def latest_resume_ats(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    resume = db.scalar(select(Resume).where(Resume.student_id == student.id).order_by(Resume.id.desc()))
    if not resume:
        return {"available": False, "message": "Upload a resume to run an ATS-style readiness check."}
    report = (resume.parsed_data or {}).get("ats_readiness")
    if not report:
        report = check_resume_ats(resume.parsed_data or {}, resume.extracted_text or "", resume.filename or "resume")
    return {"available": True, **report}

@app.get("/api/internships", tags=["Internship Knowledge Base"] )
def list_internships(q: str = "", location: str = "", work_mode: str = "", db: Session = Depends(get_db)):
    stmt=select(Internship).order_by(Internship.company,Internship.title)
    rows=db.scalars(stmt).all(); needle=q.lower().strip(); loc=location.lower().strip(); mode=work_mode.lower().strip()
    rows=[j for j in rows if (not needle or needle in f"{j.title} {j.company} {j.description} {' '.join(j.requirements or [])}".lower()) and (not loc or loc in (j.location or "").lower()) and (not mode or mode in (j.work_mode or "").lower())]
    return [{"id":j.id,"title":j.title,"company":j.company,"location":j.location,"work_mode":j.work_mode,"duration":j.duration,"description":j.description,"requirements":j.requirements or []} for j in rows]
@app.get("/api/matches", tags=["Matching Agent"] )
def get_matches(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    skills=skill_list(db,student); jobs=db.scalars(select(Internship)).all(); result=[]
    for job in jobs:
        score=score_job(job,skills,student); row=db.scalar(select(Match).where(Match.student_id==student.id,Match.internship_id==job.id))
        if row: row.score=score; row.explanation={"matched_skills":matched_skills(skills,job.requirements or [])}
        else: db.add(Match(student_id=student.id,internship_id=job.id,score=score,explanation={"matched_skills":matched_skills(skills,job.requirements or [])}))
        result.append(serialize_job(job,skills,score))
    db.commit(); return sorted(result,key=lambda x:x["score"],reverse=True)
@app.get("/api/skills/gaps", tags=["Skill Gap Agent"] )
def skill_gaps(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    # Combine manually entered skills with skills from the latest resume.
    skills = skill_list(db, student)
    have = {value.strip().lower() for value in skills if value.strip()}
    jobs = db.scalars(select(Internship)).all()

    # Build a student-specific target set instead of counting the whole library.
    ranked = sorted(jobs, key=lambda job: score_job(job, skills, student), reverse=True)
    with_overlap = [
        job for job in ranked
        if have.intersection(str(req).strip().lower() for req in (job.requirements or []))
    ]
    if with_overlap:
        target_jobs = with_overlap[:5]
    else:
        profile = student.profile or {}
        focus = " ".join([str(student.major or ""), str(profile.get("interests", ""))]).lower()
        focus_terms = {word for word in re.findall(r"[a-z][a-z+#.-]{2,}", focus)}
        focused = [
            job for job in ranked
            if focus_terms and any(term in f"{job.title} {job.description}".lower() for term in focus_terms)
        ]
        target_jobs = (focused or ranked)[:5]

    counts = {}
    for job in target_jobs:
        for requirement in (job.requirements or []):
            name = str(requirement).strip()
            if name and name.lower() not in have:
                counts[name] = counts.get(name, 0) + 1

    gaps = sorted(counts.items(), key=lambda item: (-item[1], item[0].lower()))[:8]
    return {
        "current_skills": skills,
        "target_roles": [job.title for job in target_jobs],
        "basis": "latest resume and profile skills matched against your most relevant internships",
        "gaps": [
            {
                "skill": name,
                "opportunities": count,
                "recommendation": f"Build a small project that demonstrates {name}, then add it to your portfolio.",
            }
            for name, count in gaps
        ],
    }

@app.post("/api/materials", tags=["Application Materials"] )
def create_material(data: MaterialIn, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    job=db.get(Internship,data.internship_id)
    if not job: raise HTTPException(404,"Internship not found.")
    if data.kind not in {"cover_letter","resume_summary"}: raise HTTPException(422,"Choose cover_letter or resume_summary.")
    skills=matched_skills(skill_list(db,student),job.requirements or []); name=student.full_name.split()[0]; school=student.university or "my university"; major=student.major or "my field of study"
    if data.kind=="cover_letter":
        content=f"Dear {job.company} Hiring Team,\n\nI am excited to apply for the {job.title} opportunity at {job.company}. As a {major} student at {school}, I am eager to contribute my perspective and continue growing through meaningful product work.\n\nMy experience with {', '.join(skills) if skills else 'collaborative projects and problem solving'} has helped me build a strong foundation for this role. I am especially interested in {job.description[:220].rstrip()}\n\nThank you for your time and consideration. I would welcome the opportunity to share more about my work and learn how I can contribute to {job.company}.\n\nSincerely,\n{name}"
    else: content=f"{name} | {major}\n\nPROFILE SUMMARY\n{major} student at {school} with experience in {', '.join(skills) if skills else 'coursework, team projects, and problem solving'}. Interested in applying thoughtful analysis and practical skills to the {job.title} role at {job.company}.\n\nRELEVANT SKILLS\n{', '.join(skills) if skills else 'Add skills to your profile or upload your resume to personalize this section.'}\n\nTAILORING NOTE\nReview every statement for accuracy and add specific examples from your own projects before submitting."
    asset=GeneratedAsset(student_id=student.id,internship_id=job.id,kind=data.kind,content=content); db.add(asset); db.commit(); db.refresh(asset); return {"id":asset.id,"kind":asset.kind,"content":asset.content,"internship":job.title,"company":job.company}
@app.get("/api/materials", tags=["Application Materials"] )
def list_materials(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    rows=db.scalars(select(GeneratedAsset).where(GeneratedAsset.student_id==student.id).order_by(GeneratedAsset.id.desc())).all()
    return [{"id":r.id,"kind":r.kind,"content":r.content,"internship_id":r.internship_id,"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]

@app.get("/api/interview/questions", tags=["Interview Preparation"] )
def interview_questions(internship_id: int, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    job=db.get(Internship,internship_id)
    if not job: raise HTTPException(404,"Internship not found.")
    skills=matched_skills(skill_list(db,student),job.requirements or [])
    questions=[
      {"type":"Motivation","question":f"What interests you about the {job.title} internship at {job.company}?","tip":"Connect your interests to the team's work and one concrete experience."},
      {"type":"Behavioral","question":"Tell me about a time you worked through an unclear problem.","tip":"Use Situation, Task, Action, Result. Keep your own actions specific."},
      {"type":"Role skills","question":f"How have you used {skills[0] if skills else (job.requirements or ['a relevant skill'])[0]} in a project?","tip":"Describe the context, your decisions, and the result."},
      {"type":"Collaboration","question":"How do you incorporate feedback when working with a team?","tip":"Give an example of feedback that changed your approach."},
      {"type":"Problem solving","question":f"How would you approach a first task related to {job.description[:90].rstrip()}?","tip":"Clarify the goal, identify users or constraints, then explain how you would test your approach."},
      {"type":"Your questions","question":f"What would you like to ask the {job.company} team about this internship?","tip":"Ask about mentorship, project ownership, or how the team measures a successful internship."},
    ]
    return {"internship":job.title,"company":job.company,"questions":questions}

@app.get("/api/applications", tags=["Application Tracking"] )
def list_applications(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    rows=db.execute(select(Application,Internship).join(Internship,Application.internship_id==Internship.id).where(Application.student_id==student.id).order_by(Application.created_at.desc())).all()
    return [{"id":a.id,"internship_id":a.internship_id,"title":j.title,"company":j.company,"status":a.status,"notes":a.notes or "","applied_at":a.applied_at.isoformat() if a.applied_at else None} for a,j in rows]
@app.post("/api/applications", tags=["Application Tracking"] )
def create_application(data: ApplicationIn, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    if data.status not in {"saved","applied","interview","offer","rejected"}: raise HTTPException(422,"Unsupported application status.")
    if not db.get(Internship,data.internship_id): raise HTTPException(404,"Internship not found.")
    existing=db.scalar(select(Application).where(Application.student_id==student.id,Application.internship_id==data.internship_id))
    if existing: existing.status=data.status; existing.notes=data.notes; row=existing
    else: row=Application(student_id=student.id,internship_id=data.internship_id,status=data.status,notes=data.notes,applied_at=datetime.now(timezone.utc) if data.status!="saved" else None); db.add(row)
    db.commit(); db.refresh(row); return {"id":row.id,"internship_id":row.internship_id,"status":row.status,"notes":row.notes or ""}
@app.patch("/api/applications/{application_id}", tags=["Application Tracking"] )
def update_application(application_id: int,data: ApplicationUpdate,student: Student=Depends(current_student),db: Session=Depends(get_db)):
    row=db.scalar(select(Application).where(Application.id==application_id,Application.student_id==student.id))
    if not row: raise HTTPException(404,"Application not found.")
    values=data.model_dump(exclude_unset=True)
    if "status" in values and values["status"] not in {"saved","applied","interview","offer","rejected"}: raise HTTPException(422,"Unsupported application status.")
    for key,value in values.items(): setattr(row,key,value)
    if row.status!="saved" and row.applied_at is None: row.applied_at=datetime.now(timezone.utc)
    db.commit(); return {"id":row.id,"status":row.status,"notes":row.notes or ""}

@app.get("/api/assistant/status", tags=["Career Assistant"])
def assistant_status(student: Student = Depends(current_student)):
    return {"ai_configured": llm_is_configured(), "provider": os.getenv("OPENAI_MODEL", "gpt-4o-mini") if llm_is_configured() else None}


@app.get("/api/assistant/documents", tags=["Career Assistant"])
def list_assistant_documents(student: Student = Depends(current_student), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(AssistantDocument)
        .where(AssistantDocument.student_id == student.id)
        .order_by(AssistantDocument.created_at.desc(), AssistantDocument.id.desc())
    ).all()
    return [{"id":r.id,"filename":r.filename,"text_characters":len(r.extracted_text or ""),"created_at":r.created_at.isoformat() if r.created_at else None} for r in rows]


@app.post("/api/assistant/documents", tags=["Career Assistant"])
def upload_assistant_document(
    file: UploadFile = File(...),
    student: Student = Depends(current_student),
    db: Session = Depends(get_db),
):
    filename = FSPath(file.filename or "document").name
    suffix = FSPath(filename).suffix.lower()
    if suffix not in {".pdf", ".docx"}:
        raise HTTPException(415, "Upload a PDF or DOCX document.")
    content = file.file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "Document must be under 10 MB.")
    try:
        extracted = extract_resume_text(filename, content)
    except (ResumeFormatError, ResumeReadError) as exc:
        raise HTTPException(400, str(exc)) from exc
    if not extracted:
        raise HTTPException(422, "No selectable text was found. Use a text-based PDF or DOCX document.")
    # Keep document context bounded for search and prompt assembly.
    extracted = extracted[:120000]
    row = AssistantDocument(student_id=student.id, filename=filename, extracted_text=extracted)
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id":row.id,"filename":row.filename,"text_characters":len(extracted),"created_at":row.created_at.isoformat() if row.created_at else None}


@app.post("/api/assistant", tags=["Career Assistant"])
def career_assistant(data: AssistantIn, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    message = data.message.strip()
    latest_resume = db.scalar(
        select(Resume).where(Resume.student_id == student.id).order_by(Resume.id.desc())
    )
    resume_data = (latest_resume.parsed_data or {}) if latest_resume else {}
    if not resume_data:
        resume_data = {
            "technical_skills": skill_list(db, student),
            "educational_qualifications": [],
            "work_experience": [],
            "projects": [],
            "certifications": [],
        }
    resume_data.setdefault("technical_skills", skill_list(db, student))
    profile = student.profile or {}
    jobs = db.scalars(select(Internship)).all()
    skills = skill_list(db, student)
    candidate_evidence = " ".join([
        str(student.major or ""),
        str(profile.get("interests", "")),
        " ".join(str(x) for x in (resume_data.get("educational_qualifications") or [])),
        " ".join(str(x) for x in (resume_data.get("work_experience") or [])),
        " ".join(str(x) for x in (resume_data.get("projects") or [])),
    ]).lower()
    roles = []
    for job in jobs:
        item = serialize_job(job, skills, score_job(job, skills, student))
        item["matched_skills"] = matched_skills(skills, job.requirements or [])
        item["resume_evidence"] = [
            req for req in (job.requirements or [])
            if str(req).lower() in candidate_evidence
        ]
        item["career_fit_score"] = min(99, item["score"] + min(12, len(item["resume_evidence"]) * 3))
        roles.append(item)
    roles.sort(key=lambda role: (role["career_fit_score"], role["score"]), reverse=True)

    document = None
    if data.document_id is not None:
        document_row = db.scalar(
            select(AssistantDocument).where(
                AssistantDocument.id == data.document_id,
                AssistantDocument.student_id == student.id,
            )
        )
        if not document_row:
            raise HTTPException(404, "That document was not found in your workspace.")
        document = {"filename":document_row.filename,"extracted_text":document_row.extracted_text}

    selected_role = next((role for role in roles if role["id"] == data.internship_id), None) if data.internship_id else None
    context = {
        "selected_role": selected_role,
        "candidate": {
            "university": student.university,
            "major": student.major,
            "interests": profile.get("interests", ""),
            "profile_skills": profile.get("skills", []),
            "resume": {
                key: resume_data.get(key, [])
                for key in ("technical_skills", "educational_qualifications", "work_experience", "projects", "certifications")
            },
        },
        "top_internships": roles[:10],
        "selected_document": (
            {"filename":document["filename"],"text":document["extracted_text"][:22000]}
            if document else None
        ),
    }
    response = build_local_response(message, student.full_name, resume_data, profile, roles, document, selected_role)
    agent_mode = "local"
    notice = ""
    if data.use_ai_context:
        if llm_is_configured():
            try:
                response = generate_ai_response(message, context)
                if selected_role:
                    response["role"] = selected_role["title"]
                    response["role_id"] = selected_role["id"]
                agent_mode = "ai"
            except CareerLLMError as exc:
                notice = str(exc) + " Showing grounded local guidance instead."
                agent_mode = "local_fallback"
        else:
            notice = "AI provider is not configured. Showing grounded local guidance instead."
            agent_mode = "local_fallback"

    response["agent_mode"] = agent_mode
    response["notice"] = notice
    user_record = ConversationMessage(student_id=student.id, role="user", content=message)
    assistant_record = ConversationMessage(student_id=student.id, role="assistant", content=response["reply"], structured_data=response)
    db.add_all([user_record, assistant_record])
    db.commit()
    return response


@app.get("/api/assistant/history", tags=["Career Assistant"] )
def assistant_history(student: Student=Depends(current_student),db: Session=Depends(get_db)):
    rows=db.scalars(select(ConversationMessage).where(ConversationMessage.student_id==student.id).order_by(ConversationMessage.id.desc()).limit(30)).all()
    return [{"role":r.role,"content":r.content,"payload":r.structured_data or None,"created_at":r.created_at.isoformat() if r.created_at else None} for r in reversed(rows)]
