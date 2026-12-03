# Pathway – AI-Powered Internship Recommendation Platform

### Discover Opportunities. Match Your Skills. Build Your Career.

Pathway is a full-stack AI-powered internship discovery, recommendation, and career preparation platform designed to help students identify relevant internship opportunities based on their skills, qualifications, and career interests.

The platform combines semantic search, skill-based matching, resume parsing, and an AI-powered Career Assistant to make internship discovery and career preparation more efficient.

---

## Key Features

- **Internship Knowledge Base:** Centralized collection of internship opportunities with required and preferred skills.
- **Semantic Search:** Discover internships based on meaning rather than exact keyword matching.
- **AI-Powered Job Matching:** Compare student skills with internship requirements.
- **Match Score:** Evaluate internship compatibility using a score from 0–100.
- **Resume Parsing:** Extract skills, education, experience, projects, and certifications from resumes.
- **Hybrid Resume Parsing:** Combine rule-based parsing with optional LLM-based extraction.
- **Career Assistant:** Get role recommendations, interview questions, preparation roadmaps, and learning paths.
- **Application Tracking:** Track saved, applied, interview, offer, and rejected applications.
- **Interview Preparation:** Generate role-specific interview questions and answer-preparation tips.
- **Cover Letter Generation:** Generate role-specific cover letters and resume summaries.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Authentication | Signed Bearer Tokens |
| Password Security | PBKDF2 Hashing |
| AI Integration | OpenAI-Compatible API |
| Resume Processing | PDF, DOCX, ODT, TXT |

## How It Works

1. Students create an account and provide their profile information.
2. Students upload their resumes.
3. The resume parser extracts relevant skills and qualifications.
4. The system searches the internship knowledge base.
5. Semantic retrieval identifies relevant internship opportunities.
6. The matching engine calculates compatibility scores.
7. Students receive internship recommendations with match explanations and skill gaps.
8. The Career Assistant supports interview preparation and career planning.

## Core Architecture Modules

### 1. Internship Knowledge Base
Maintains internship listings with required and preferred skills.

### 2. Semantic Search
Uses PostgreSQL full-text knowledge retrieval to help students find relevant internship opportunities.

### 3. Job Matching Engine
Calculates skill-based compatibility scores and provides match explanations, skill gaps, and next-step suggestions.

### 4. Resume Parsing
Supports three parsing approaches:
- Regex-based parsing
- LLM-based structured JSON parsing
- Hybrid parsing with regex fallback

### 5. Career Assistant
Provides resume-grounded career guidance, role recommendations, interview preparation, learning paths, and document-based question answering.

### 6. Application Tracking
Allows students to manage their internship application progress and notes.

## Resume Parsing

Pathway supports resume uploads in PDF, DOCX, ODT, and TXT formats, with a maximum file size of 10 MB.

Extracted information includes:
- Full name
- Email and phone number
- Technical skills
- Educational qualifications
- Work experience
- Projects
- Certifications
- Missing fields

Regex and Hybrid parsing can work without an API key. Standalone LLM parsing requires an OpenAI-compatible API configuration.

## Career Assistant and AI Integration

The Career Assistant provides:
- Career role recommendations based on resume information.
- Technical and HR interview questions.
- Answer preparation guidance.
- Career preparation roadmaps.
- Personalized learning paths.
- Reference-document question answering.

It supports PDF and DOCX reference-document uploads up to 10 MB.

AI consent is required before sending career-relevant resume information or selected documents to the configured AI provider. Without consent or a configured provider, grounded local guidance is used.

## Security and Privacy

- Passwords are stored using salted PBKDF2 hashes.
- Authentication uses signed bearer tokens.
- Resume parsing defaults to local regex processing.
- External AI processing requires user consent.
- API credentials are configured through environment variables.

## Application Screenshots
## Application Screenshots

### Home Page
![Home Page](screenshots/Home%20page.png)

### Student Dashboard
![Student Dashboard](pathway_app/screenshots/Internship Matching.png)

### Internship Matching
![Internship Matching](screenshots/Internship%20Matching.png)

## Installation and Setup

### Prerequisites
- Python
- PostgreSQL

### 1. Clone the repository

```bash
git clone https://github.com/raghaviA-62/Pathway-AI-Internship-Recommendation.git
cd Pathway-AI-Internship-Recommendation/pathway_app
```

### 2. Create a PostgreSQL database

Create a database named:

```sql
CREATE DATABASE pathway;
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and configure:

- DATABASE_URL
- JWT_SECRET
- OPENAI_API_KEY (optional)

Use a strong, randomly generated JWT secret.

### 4. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Start the application

```bash
uvicorn app.main:app --reload
```

### 7. Open the application

Application:

http://127.0.0.1:8000

API Documentation:

http://127.0.0.1:8000/docs

On first startup, SQLAlchemy creates the database tables and seeds sample internship listings and PostgreSQL full-text knowledge chunks.

## Testing

Run the parser and Career Assistant unit tests:

```bash
python -m unittest discover -s tests -v
```

## Future Enhancements

- Advanced personalized recommendation algorithms.
- Enhanced skill verification mechanisms.
- Improved internship matching and ranking.
- Additional career analytics and insights.
- Deployment and scalability improvements.

## Project Information

**Project Name:** Pathway – AI-Powered Internship Recommendation Platform

**Category:** Artificial Intelligence | Career Technology | Internship Recommendation

**Repository:** [GitHub – Pathway](https://github.com/raghaviA-62/Pathway-AI-Internship-Recommendation)

---

### Pathway
*Making Internship Discovery Smarter.*
