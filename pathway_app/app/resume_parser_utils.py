"""Shared resume file extraction and JSON normalization helpers."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
import zipfile
import xml.etree.ElementTree as ET

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".odt", ".txt"}

class ResumeFormatError(ValueError):
    """The uploaded filename uses a format we do not support."""

class ResumeReadError(ValueError):
    """The resume file is damaged or cannot be read."""


def extract_resume_text(filename: str, content: bytes) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ResumeFormatError("Upload a PDF, DOCX, ODT, or TXT resume.")
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader
            text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages)
        elif suffix == ".docx":
            from docx import Document
            doc = Document(BytesIO(content))
            parts = [p.text for p in doc.paragraphs]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))
            text = "\n".join(parts)
        elif suffix == ".odt":
            with zipfile.ZipFile(BytesIO(content)) as archive:
                xml = archive.read("content.xml")
            root = ET.fromstring(xml)
            text = "\n".join(
                " ".join(item.itertext()).strip()
                for item in root.iter()
                if item.tag.endswith(("}p", "}h"))
            )
        else:
            text = content.decode("utf-8-sig", errors="replace")
    except ResumeFormatError:
        raise
    except Exception as exc:
        raise ResumeReadError("Could not read this file. Please check that it is a valid PDF, DOCX, ODT, or TXT resume.") from exc

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def normalize_resume_data(data: dict | None) -> dict:
    """Return the stable JSON contract used by every parser implementation."""
    data = data if isinstance(data, dict) else {}
    text_fields = ("full_name", "email_address", "phone_number")
    list_fields = (
        "technical_skills",
        "educational_qualifications",
        "work_experience",
        "projects",
        "certifications",
    )
    result = {}
    for key in text_fields:
        value = data.get(key)
        result[key] = str(value).strip() if value and str(value).strip() else None
    for key in list_fields:
        value = data.get(key) or []
        if isinstance(value, str):
            value = re.split(r"[\n;•]+", value)
        if not isinstance(value, list):
            value = [value]
        clean, seen = [], set()
        for item in value:
            item = re.sub(r"\s+", " ", str(item)).strip(" •|")
            if item and item.lower() not in seen:
                seen.add(item.lower())
                clean.append(item)
        result[key] = clean
    result["missing_fields"] = [
        key for key in (*text_fields, *list_fields)
        if (not result[key] if key in text_fields else not result[key])
    ]
    return result
