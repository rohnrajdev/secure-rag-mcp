import logging
import os
import unittest
from unittest.mock import patch

from secure_rag_mcp import server


class McpCallLogTests(unittest.TestCase):
    def setUp(self):
        os.environ["RAG_API_KEYS"] = "finance:finance-test-key"
        os.environ["RAG_API_KEY"] = "finance-test-key"

    def test_read_logs_name_not_body(self):
        secret = "Salary band table that must not be logged"
        with (
            patch("secure_rag_mcp.server.retrieval.read_file", return_value=secret),
            self.assertLogs("secure_rag_mcp.audit", level=logging.INFO) as logs,
        ):
            text = server.read_document("finance_expense_policy.md")

        self.assertEqual(text, secret)
        recorded = "\n".join(logs.output)
        self.assertIn("tool=read_document", recorded)
        self.assertIn("team=finance", recorded)
        self.assertIn("query=finance_expense_policy.md", recorded)
        self.assertIn("outcome=found", recorded)
        self.assertIn("time=", recorded)
        self.assertNotIn(secret, recorded)
        self.assertNotIn("finance-test-key", recorded)

    def test_restricted_read_logs_not_found(self):
        with (
            patch(
                "secure_rag_mcp.server.retrieval.read_file",
                side_effect=ValueError("File not found or type not allowed: hr_salary_bands.md"),
            ),
            self.assertLogs("secure_rag_mcp.audit", level=logging.INFO) as logs,
        ):
            with self.assertRaises(ValueError):
                server.read_document("hr_salary_bands.md")

        recorded = "\n".join(logs.output)
        self.assertIn("outcome=not_found", recorded)
        self.assertNotIn("Salary", recorded)
