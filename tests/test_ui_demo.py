import os
import tempfile
import unittest
from pathlib import Path

import secure_rag_mcp.api as api
from fastapi.testclient import TestClient
from secure_rag_mcp.auth import install_team_keys, key_label, make_team_keys, team_for_key
from eval.questions import load_cases, score_case


class KeyTests(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("RAG_API_KEYS", None)

    def test_each_team_gets_its_own_key(self):
        keys = make_team_keys()
        install_team_keys(keys)
        self.assertEqual(set(keys), {"hr", "finance", "all"})
        self.assertEqual(len(set(keys.values())), 3)
        for team, key in keys.items():
            self.assertEqual(team_for_key(key), team)
            label = key_label(team, key)
            self.assertIn(f"API key for {team}", label)
            self.assertNotIn(key, label)


class AnswerKeyTests(unittest.TestCase):
    def test_loads_every_scored_question(self):
        cases = load_cases()
        by_number = {case["number"]: case for case in cases}
        self.assertEqual(sorted(by_number), list(range(1, 45)))
        self.assertEqual(by_number[1]["team"], "hr")
        self.assertIn("hr_leave_policy_v2.md", by_number[1]["files"])
        self.assertEqual(by_number[11]["team"], "all")
        self.assertEqual(by_number[15]["files"], ["employee_handbook.md"])
        self.assertEqual(by_number[40]["team"], "finance")
        self.assertTrue(by_number[40]["refusal"])
        self.assertTrue(by_number[41]["refusal"])
        self.assertEqual(by_number[41]["team"], "all")

    def test_old_leave_number_is_not_required(self):
        case = {"expected": "24 days (not 20, which is the old version)", "files": ["hr_leave_policy_v2.md"], "refusal": False}
        scored = score_case(case, "Employees receive 24 days.", ["hr_leave_policy_v2.md"])
        self.assertTrue(scored["correct"])
        missed = score_case(case, "I don't know.", [])
        self.assertFalse(missed["correct"])

    def test_refusal_needs_an_empty_citation_list(self):
        case = {"expected": "Not in any document", "files": [], "refusal": True}
        self.assertTrue(score_case(case, "I don't know.", [])["correct"])
        self.assertFalse(score_case(case, "I don't know.", ["hr_salary_bands.md"])["correct"])


class DemoApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["DEMO_RESULTS_DIR"] = self.tmp.name
        api._demo_rows.clear()
        api._demo_path = None
        api.demo_finished.clear()
        self.client = TestClient(api.app)

    def tearDown(self):
        os.environ.pop("RAG_DEMO", None)
        os.environ.pop("RAG_API_KEYS", None)
        os.environ.pop("DEMO_RESULTS_DIR", None)
        self.tmp.cleanup()

    def test_demo_is_hidden_until_the_ui_runner_starts(self):
        os.environ.pop("RAG_DEMO", None)
        self.assertEqual(self.client.get("/demo/questions").status_code, 404)

    def test_demo_lists_questions_without_the_answer_key(self):
        os.environ["RAG_DEMO"] = "1"
        install_team_keys(make_team_keys())
        response = self.client.get("/demo/questions")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body["questions"]), 44)
        first = body["questions"][0]
        self.assertEqual(first["team"], "hr")
        self.assertIn("API key for hr", first["label"])
        self.assertNotIn(first["key"], first["label"])
        self.assertEqual(team_for_key(first["key"]), "hr")
        self.assertNotIn("90,000", response.text)
        self.assertNotIn("not 20", response.text)
        saved = self.client.post(
            "/demo/result",
            json={"number": 36, "answer": "I don't know.", "citations": []},
        )
        self.assertEqual(saved.status_code, 200)
        self.assertTrue(saved.json()["correct"])
        finished = self.client.post("/demo/finished")
        self.assertTrue(api.demo_finished.is_set())
        stored = finished.json()["stored"]
        self.assertIn(self.tmp.name, stored)
        text = Path(stored).read_text(encoding="utf-8")
        self.assertNotIn(first["key"], text)
