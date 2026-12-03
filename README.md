Pathway – AI-Powered Internship Recommendation Platform

Discover Opportunities. Match Your Skills. Build Your Career.

Pathway is an AI-powered internship discovery and recommendation platform designed to help students identify relevant internship opportunities based on their verified skills, qualifications, and career interests.

Key Features

Internship Knowledge Base: A centralized collection of internship opportunities with required and preferred skills.

Semantic Search: Find internships based on meaning rather than exact keyword matching.

AI-Powered Job Matching: Match student skills with internship requirements.

Match Score: Evaluate internship suitability using a score from 0–100.

Skill-Based Recommendations: Help students discover opportunities aligned with their capabilities.

How It Works

Students provide their skills and qualifications.

The system identifies relevant internship opportunities.

Semantic search retrieves suitable opportunities.

The matching engine compares student skills with internship requirements.

Students receive relevant internship recommendations with match scores.

# Pathway Career Companion

A full-stack internship matching and interview preparation MVP built with Python, FastAPI, and PostgreSQL. The dashboard connects the nine architecture modules to working API flows.

## Run locally

1. Install PostgreSQL and create a database named `pathway`.
2. Copy `.env.example` to `.env`; set `DATABASE_URL` and a long random `JWT_SECRET`.
3. Create and activate a virtual environment.
4. Install dependencies: `pip install -r requirements.txt`.
5. Run `uvicorn app.main:app --reload` from this directory.
6. Open http://127.0.0.1:8000. API docs are at http://127.0.0.1:8000/docs.

On first start, SQLAlchemy creates the tables and seeds sample internship listings plus PostgreSQL full-text knowledge chunks. Resume uploads accept PDF, DOCX, ODT, and TXT up to 10 MB. Career Assistant reference-document uploads accept PDF and DOCX up to 10 MB; extracted text and structured chat responses are stored per student.

## Implemented product flows

- Account creation with email, then sign-in with full name and password; passwords use salted PBKDF2 hashes and sessions use signed bearer tokens. Successful sign-in opens the internship matching view.
- Student profile editing, resume upload, and resume parsing through three separate modules: app/regex_parser.py (regex/rules), app/llm_parser.py (structured JSON via an OpenAI-compatible API), and app/hybrid_parser.py (regex plus optional LLM, with regex fallback).
- Resume JSON fields: full name, email, phone, technical skills, educational qualifications, work experience, projects, certifications, and missing fields. Regex and hybrid modes work without an API key; the standalone LLM mode requires OPENAI_API_KEY in .env.
- Internship listing search and PostgreSQL full-text knowledge retrieval.
- Skill-based compatibility scoring, match explanations, skill gaps, and next-step suggestions.
- Role-specific cover-letter and resume-summary drafts.
- Interview question sets with answer-preparation tips.
- Application tracking with saved, applied, interview, offer, and rejected statuses plus notes.
- Resume-grounded Career Assistant with role recommendations using extracted skills, education, experience, and projects; role-specific technical/HR interview questions, answer guidance, preparation roadmaps, and learning paths.

The Career Assistant accepts PDF/DOCX reference documents, stores extracted text per student, answers document questions, and saves structured prep responses in chat history. Check the AI consent box for one reply to send career-relevant resume fields and any selected document to the configured OpenAI-compatible provider. Without consent or a configured provider, grounded local guidance is used. Configure OPENAI_API_KEY and optionally OPENAI_MODEL / OPENAI_BASE_URL in .env for AI responses. Regex parsing is the default and keeps resume text local; LLM and Hybrid resume parsing send resume text to the configured provider.


## Tests

Run the parser and Career Assistant unit checks with:

    python -m unittest discover -s tests -v

    
Future Enhancements

Personalized internship recommendations

Improved skill verification

Advanced semantic matching

Internship application tracking

Author

Developed as an AI-powered internship discovery and job-matching project.

Pathway – Making Internship Discovery Smarter.

