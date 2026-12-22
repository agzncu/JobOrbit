"""Offline checks with synthetic data only. Run from backend/."""
import os
import unittest
from types import SimpleNamespace

os.environ["RECRUITOPS_DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["RECRUITOPS_API_TOKEN"] = ""

from fastapi.testclient import TestClient
from apps.api import ats_report
from apps.api.main import app
from test_internship_resume_match import test_version_changes_order_and_missing_evidence_stays_unscored


class WorkbenchTest(unittest.TestCase):
    def test_change_resume(self):
        test_version_changes_order_and_missing_evidence_stays_unscored()

    def test_ats(self):
        record = SimpleNamespace(filename="sample.txt", extracted_text="项目经历\n数据分析与 SQL",
                                 sections=[], layout={})
        report = ats_report.inspect(record)
        self.assertEqual([g["id"] for g in report["groups"]], list("ABCDE"))

    def test_pages(self):
        # No lifespan here: do not start mail, scheduled tasks or external services.
        client = TestClient(app)
        page = client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("resume-studio-frame", page.text)
        resume = client.get("/resume-studio/")
        self.assertEqual(resume.status_code, 200)
        self.assertIn("/resume-studio/assets/", resume.text)
        self.assertEqual(client.get("/api/internship-regions").status_code, 200)

    def test_routes(self):
        paths = app.openapi()["paths"]
        for endpoint in ["parse", "assessment", "versions/list", "internships/search"]:
            self.assertIn("post", paths["/api/local-ui/resumes/" + endpoint])
        self.assertIn("get", paths["/api/internships"])
