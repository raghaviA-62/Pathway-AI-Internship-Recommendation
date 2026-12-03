import io
import json
import os
import unittest
import zipfile
from unittest.mock import patch

from docx import Document

from app.career_agent import build_local_response, generate_ai_response
from app.llm_parser import LLMParserConfigurationError, parse_resume_text as parse_resume_llm
from app.resume_parser_utils import ResumeFormatError, extract_resume_text


class CareerAssistantTests(unittest.TestCase):
    def setUp(self):
        self.resume = {
            "technical_skills": ["python", "sql"],
            "educational_qualifications": ["BSc Computer Science, North University, 2026"],
            "work_experience": ["Data analyst intern at Sample Co"],
            "projects": ["Built a Python analytics dashboard"],
            "certifications": ["Cloud basics"],
        }
        self.roles = [
            {
                "id": 7, "title": "Data Science Intern", "company": "Sample",
                "score": 78, "career_fit_score": 87, "requirements": ["python", "sql", "machine learning"],
                "matched_skills": ["python", "sql"],
            },
            {
                "id": 8, "title": "Product Design Intern", "company": "Sample",
                "score": 35, "career_fit_score": 35, "requirements": ["figma", "prototyping"],
                "matched_skills": [],
            },
        ]

    def test_role_recommendations_use_resume_evidence(self):
        result = build_local_response(
            "Which role can I apply for based on my resume?",
            "Asha Kumar", self.resume, {"skills": ["python", "sql"]}, self.roles,
        )
        self.assertEqual(result["role_id"], 7)
        self.assertIn("education", result["reply"])
        self.assertIn("work experience", result["reply"])
        self.assertIn("projects", result["reply"])

    def test_role_interview_prep_includes_technical_hr_and_roadmap(self):
        result = build_local_response(
            "Prepare me for an interview",
            "Asha Kumar", self.resume, {}, self.roles, selected_role=self.roles[0],
        )
        categories = {item["category"] for item in result["questions"]}
        self.assertIn("Technical", categories)
        self.assertIn("HR", categories)
        self.assertTrue(result["roadmap"])
        self.assertTrue(result["learning_path"])
        self.assertTrue(all(item["guidance"] for item in result["questions"]))

    def test_document_q_and_a_uses_selected_document(self):
        doc = {
            "filename": "guide.docx",
            "extracted_text": "Interns should review Python fundamentals.\\n\\nThe interview includes a SQL exercise.",
        }
        result = build_local_response(
            "Generate questions and answers from my selected document",
            "Asha Kumar", self.resume, {}, self.roles, doc,
        )
        self.assertTrue(result["questions"])
        self.assertEqual(result["questions"][0]["category"], "Document")
        self.assertIn("guide.docx", result["reply"])

    def test_document_answer_returns_relevant_passage(self):
        doc = {
            "filename": "guide.pdf",
            "extracted_text": "The office is in Toronto.\\n\\nThe coding test uses SQL joins and aggregation.",
        }
        result = build_local_response(
            "What is covered in the SQL exercise in this document?",
            "Asha Kumar", self.resume, {}, self.roles, doc,
        )
        self.assertIn("SQL joins", result["reply"])

    def test_docx_extraction_and_invalid_extension(self):
        document = Document()
        document.add_paragraph("Project experience: built a data dashboard.")
        content = io.BytesIO()
        document.save(content)
        extracted = extract_resume_text("candidate.docx", content.getvalue())
        self.assertIn("data dashboard", extracted)
        with self.assertRaises(ResumeFormatError):
            extract_resume_text("candidate.exe", b"not a resume")

    def test_llm_parser_reports_missing_api_key(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            with self.assertRaises(LLMParserConfigurationError):
                parse_resume_llm("Candidate resume text")

    def test_ai_response_structured_output(self):
        class MockResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self):
                result = {
                    "choices": [{"message": {"content": json.dumps({
                        "reply": "Prepare the listed project example.",
                        "role": "Data Science Intern",
                        "role_id": 7,
                        "questions": [{"category": "Technical", "question": "How did you analyze data?", "guidance": "Explain the steps."}],
                        "topics": ["Python"],
                        "roadmap": ["Review projects"],
                        "learning_path": ["Practice SQL"],
                        "recommendations": ["Use an example"],
                    })}}],
                }
                return json.dumps(result).encode()

        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}), patch("app.career_agent.urlopen", return_value=MockResponse()):
            result = generate_ai_response("Prepare me", {"candidate": {"resume": self.resume}})
        self.assertEqual(result["role_id"], 7)
        self.assertEqual(result["questions"][0]["category"], "Technical")
        self.assertEqual(result["learning_path"], ["Practice SQL"])


if __name__ == "__main__":
    unittest.main()
