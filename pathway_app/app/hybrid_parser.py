"""Hybrid resume parser: regex results plus optional LLM extraction."""
from __future__ import annotations

from .llm_parser import parse_resume_text as llm_parse, LLMParserConfigurationError, LLMParserRequestError
from .regex_parser import parse_resume_text as regex_parse
from .resume_parser_utils import extract_resume_text, normalize_resume_data


def parse_resume_text(text: str) -> dict:
    rules = regex_parse(text)
    metadata = {"approach": "hybrid", "llm_used": False, "fallback_reason": None}
    try:
        llm = llm_parse(text)
        metadata["llm_used"] = True
    except (LLMParserConfigurationError, LLMParserRequestError) as exc:
        llm = {}
        metadata["fallback_reason"] = str(exc)

    merged = {}
    for key in ("full_name", "email_address", "phone_number"):
        merged[key] = rules.get(key) or llm.get(key)
    for key in ("technical_skills", "educational_qualifications", "work_experience", "projects", "certifications"):
        merged[key] = list(rules.get(key) or []) + list(llm.get(key) or [])
    result = normalize_resume_data(merged)
    result["parser_metadata"] = metadata
    return result


def parse_resume_file(filename: str, content: bytes) -> dict:
    return parse_resume_text(extract_resume_text(filename, content))
