import logging
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from secure_rag_mcp.api import app


class AskApiTests(unittest.TestCase):
    def setUp(self):
        os.environ["RAG_API_KEYS"] = "hr:hr-test-key,finance:finance-test-key,all:all-test-key"
        self.client = TestClient(app)

    def test_home_page_is_the_chat_ui(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("What do you want to know?", response.text)
        self.assertIn("/static/app.js", response.text)

    @patch("secure_rag_mcp.api.answer_question")
    def test_missing_key_is_rejected(self, answer):
        response = self.client.post("/ask", json={"query": "annual leave"})
        self.assertEqual(response.status_code, 401)
        answer.assert_not_called()

    @patch("secure_rag_mcp.api.answer_question")
    def test_key_selects_team_and_log_hides_secret_text(self, answer):
        answer.return_value = {
            "answer": "Employees receive 24 days [1].",
            "citations": [{"text": "RESTRICTED-CHUNK-TEXT"}],
        }
        with self.assertLogs("secure_rag_mcp.audit", level=logging.INFO) as logs:
            response = self.client.post(
                "/ask",
                json={"query": "How many days of annual leave?"},
                headers={"Authorization": "Bearer hr-test-key"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(answer.call_args.kwargs["team"], "hr")
        recorded = "\n".join(logs.output)
        self.assertIn("time=", recorded)
        self.assertIn("tool=ask", recorded)
        self.assertIn("team=hr", recorded)
        self.assertIn("outcome=answered", recorded)
        self.assertIn("query=How many days of annual leave?", recorded)
        self.assertNotIn("hr-test-key", recorded)
        self.assertNotIn("RESTRICTED-CHUNK-TEXT", recorded)

    @patch(
        "secure_rag_mcp.api.answer_question",
        return_value={"answer": "No matching documents.", "citations": []},
    )
    def test_unknown_key_matches_hidden_result_shape(self, _answer):
        denied = self.client.post(
            "/ask",
            json={"query": "salary bands"},
            headers={"Authorization": "Bearer wrong-key"},
        )
        self.assertEqual(denied.status_code, 401)
        _answer.assert_not_called()
