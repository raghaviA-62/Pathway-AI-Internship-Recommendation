"""Explainable, heuristic ATS-readiness checks for parsed resumes."""
from __future__ import annotations

from pathlib import Path
import re


def check_resume_ats(parsed: dict, text: str, filename: str) -> dict:
    text = text or ""
    words = re.findall(r"\b[\w+#.-]+\b", text)
    lower = text.lower()
    sections = {
        "Education": bool(parsed.get("educational_qualifications")) or bool(re.search(r"\b(education|academic background)\b", lower)),
        "Experience": bool(parsed.get("work_experience")) or bool(re.search(r"\b(experience|employment history|internship)\b", lower)),
        "Projects": bool(parsed.get("projects")) or bool(re.search(r"\b(projects?|portfolio)\b", lower)),
        "Skills": bool(parsed.get("technical_skills")) or bool(re.search(r"\b(skills|technologies)\b", lower)),
    }
    ext = Path(filename or "").suffix.lower()
    checks = [
        {"name": "Name and contact details", "passed": bool(parsed.get("full_name") and parsed.get("email_address")), "points": 15, "suggestion": "Include your name and a professional email at the top."},
        {"name": "Phone number", "passed": bool(parsed.get("phone_number")), "points": 5, "suggestion": "Add a reachable phone number if you want recruiters to contact you by phone."},
        {"name": "Education section", "passed": sections["Education"], "points": 15, "suggestion": "Use a clear Education heading and list your degree, institution, and expected graduation date."},
        {"name": "Experience section", "passed": sections["Experience"], "points": 15, "suggestion": "Use a clear Experience heading and describe relevant work, internships, or volunteering."},
        {"name": "Projects section", "passed": sections["Projects"], "points": 15, "suggestion": "Add a Projects section with your contribution, tools, and measurable outcome."},
        {"name": "Technical skills", "passed": sections["Skills"] and len(parsed.get("technical_skills") or []) >= 2, "points": 15, "suggestion": "List relevant technical skills using the same terms as the roles you are targeting."},
        {"name": "Readable resume length", "passed": 150 <= len(words) <= 1800, "points": 10, "suggestion": "Use selectable text and keep the resume concise; this check expects roughly 150–1,800 words."},
        {"name": "Supported document format", "passed": ext in {".pdf", ".docx", ".odt", ".txt"}, "points": 10, "suggestion": "Use a text-readable PDF or DOCX unless the employer requests a different format."},
    ]
    score = sum(item["points"] for item in checks if item["passed"])
    return {
        "score": score,
        "label": "Strong ATS basics" if score >= 80 else "Good start" if score >= 60 else "Needs attention",
        "disclaimer": "Heuristic formatting and content checklist; this is not a score from an employer ATS and cannot guarantee screening results.",
        "checks": checks,
    }
