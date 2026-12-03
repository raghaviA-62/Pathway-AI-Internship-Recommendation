"""LLM resume parser using an OpenAI-compatible chat-completions API.

Configure OPENAI_API_KEY and optionally OPENAI_MODEL / OPENAI_BASE_URL.
"""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .resume_parser_utils import extract_resume_text, normalize_resume_data

class LLMParserConfigurationError(RuntimeError):
    pass

class LLMParserRequestError(RuntimeError):
    pass


def parse_resume_text(text: str) -> dict:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise LLMParserConfigurationError("LLM parsing requires OPENAI_API_KEY. Set it in .env or choose Regex / Hybrid fallback.")

    endpoint = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions").rstrip("/")
    if endpoint.endswith("/v1"):
        endpoint += "/chat/completions"
    elif not endpoint.endswith("/chat/completions"):
        endpoint += "/v1/chat/completions"
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    schema = {
        "full_name": "string or null",
        "email_address": "string or null",
        "phone_number": "string or null",
        "technical_skills": ["string"],
        "educational_qualifications": ["string"],
        "work_experience": ["string"],
        "projects": ["string"],
        "certifications": ["string"],
    }
    system = (
        "Extract factual candidate information from the resume. Do not infer details that are not present. "
        "Return one JSON object matching the supplied keys. Use null for missing scalar fields and empty arrays "
        "for missing lists. Keep education, work, projects, and certifications concise and faithful to the source."
    )
    prompt = "Return JSON with this shape: " + json.dumps(schema) + "\nRESUME TEXT:\n" + (text or "")[:60000]
    payload = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            answer = json.loads(response.read().decode("utf-8"))
        content = answer["choices"][0]["message"]["content"]
        result = json.loads(content)
    except HTTPError as exc:
        raise LLMParserRequestError("LLM provider returned HTTP " + str(exc.code) + ". Check API settings and try again.") from exc
    except (URLError, TimeoutError) as exc:
        raise LLMParserRequestError("Could not reach the configured LLM provider. Check the network and API URL.") from exc
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise LLMParserRequestError("LLM provider returned an invalid structured response.") from exc
    return normalize_resume_data(result)


def parse_resume_file(filename: str, content: bytes) -> dict:
    return parse_resume_text(extract_resume_text(filename, content))
