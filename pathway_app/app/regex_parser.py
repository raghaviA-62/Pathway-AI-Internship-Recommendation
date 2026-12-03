"""Regex/rule-based resume parser. No LLM is called from this module."""
from __future__ import annotations

import re
from .resume_parser_utils import extract_resume_text, normalize_resume_data

TECH_SKILLS = {
    "python", "java", "javascript", "typescript", "c", "c++", "c#", "go", "rust",
    "sql", "postgresql", "mysql", "mongodb", "fastapi", "django", "flask",
    "react", "angular", "vue", "node.js", "html", "css", "git", "docker",
    "kubernetes", "aws", "azure", "gcp", "machine learning", "deep learning",
    "data analysis", "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch",
    "tableau", "power bi", "excel", "figma", "rest api", "graphql", "linux",
}

HEADING = re.compile(
    r"^(education(?:al qualifications?)?|academic background|work experience|"
    r"professional experience|employment history|experience|technical skills?|skills|"
    r"projects?(?: and research)?|certifications?(?: and licenses?)?|licenses?)"
    r"\s*[:|—-]*\s*$",
    re.I,
)
SECTION_ALIASES = {
    "education": "educational_qualifications",
    "educational qualifications": "educational_qualifications",
    "academic background": "educational_qualifications",
    "work experience": "work_experience",
    "professional experience": "work_experience",
    "employment history": "work_experience",
    "experience": "work_experience",
    "technical skills": "technical_skills",
    "skills": "technical_skills",
    "project": "projects",
    "projects": "projects",
    "projects and research": "projects",
    "certifications": "certifications",
    "certifications and licenses": "certifications",
    "licenses": "certifications",
}


def _section_name(line: str):
    clean = line.strip().strip(":|—-").lower()
    return SECTION_ALIASES.get(clean) if HEADING.match(line.strip()) else None


def parse_resume_text(text: str) -> dict:
    lines = [re.sub(r"\s+", " ", line).strip(" •|·\t") for line in (text or "").splitlines()]
    lines = [line for line in lines if line]
    parsed = {key: [] for key in ("technical_skills", "educational_qualifications", "work_experience", "projects", "certifications")}
    section = None
    for line in lines:
        found = _section_name(line)
        if found:
            section = found
            continue
        if section and len(line) < 600:
            parsed[section].append(line)

    email = re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text or "", re.I)
    phone_match = re.search(r"(?:phone|mobile|tel(?:ephone)?)\s*[:—-]?\s*(\+?\d[\d ().-]{6,}\d)", text or "", re.I)
    phone = phone_match or next(
        (match for match in re.finditer(r"(?<!\w)\+?\d[\d ().-]{6,}\d(?!\w)", text or "")
         if len(re.sub(r"\D", "", match.group(0))) >= 7
         and not re.fullmatch(r"20\d{2}\s*[-–/]\s*20\d{2}", match.group(0).strip())),
        None,
    )
    full_name = None
    for line in lines[:8]:
        if ("@" in line or re.search(r"\d", line)
                or re.search(r"resume|curriculum vitae|portfolio|linkedin|github", line, re.I)):
            continue
        words = line.split()
        if 2 <= len(words) <= 5 and re.fullmatch(r"[A-Za-z][A-Za-z .'-]+", line):
            full_name = line.title()
            break

    # Skill section entries may contain comma-separated or bullet-separated values.
    section_skills = []
    for line in parsed["technical_skills"]:
        section_skills.extend(re.split(r"[,;|•·]", line))
    found_skills = []
    lower = (text or "").lower()
    for skill in sorted(TECH_SKILLS, key=len, reverse=True):
        if re.search(r"(?<![a-z0-9+#])" + re.escape(skill) + r"(?![a-z0-9+#])", lower):
            found_skills.append(skill)
    found_skills.extend(section_skills)

    # Keep section headings and contact lines out of extracted experience/project items.
    for key in ("educational_qualifications", "work_experience", "projects", "certifications"):
        parsed[key] = [x for x in parsed[key] if not re.match(r"^(?:•|[-–—])?\s*$", x)]

    return normalize_resume_data({
        "full_name": full_name,
        "email_address": email.group(0) if email else None,
        "phone_number": phone_match.group(1).strip() if phone_match else phone.group(0).strip() if phone else None,
        **parsed,
        "technical_skills": found_skills,
    })


def parse_resume_file(filename: str, content: bytes) -> dict:
    return parse_resume_text(extract_resume_text(filename, content))
