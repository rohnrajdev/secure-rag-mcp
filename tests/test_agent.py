import unittest
from unittest.mock import patch

from secure_rag_mcp.agent import answer_question


class AnswerQuestionTests(unittest.TestCase):
    @patch("secure_rag_mcp.agent.vectorstore.search", return_value=[])
    @patch("secure_rag_mcp.agent._chat")
    def test_no_hits_skips_model(self, chat, _search):
        result = answer_question("anything")
        self.assertEqual(result, {"answer": "No matching documents.", "citations": []})
        chat.assert_not_called()

    @patch("secure_rag_mcp.agent._chat")
    @patch("secure_rag_mcp.agent.vectorstore.search")
    def test_cites_retrieved_chunks(self, search, chat):
        search.return_value = [
            {
                "file": "hr_leave_policy_v2.md",
                "chunk": 4,
                "section": "Annual leave",
                "distance": 0.12,
                "text": "Employees receive 20 days of annual leave.",
            }
        ]
        chat.return_value.invoke.return_value.content = "Employees receive 20 days [1]."

        result = answer_question("how much annual leave")

        self.assertEqual(result["answer"], "Employees receive 20 days [1].")
        self.assertEqual(
            result["citations"],
            [
                {
                    "n": 1,
                    "file": "hr_leave_policy_v2.md",
                    "chunk": 4,
                    "section": "Annual leave",
                    "text": "Employees receive 20 days of annual leave.",
                }
            ],
        )
        prompt = chat.return_value.invoke.call_args.args[0]
        self.assertIn("[1] hr_leave_policy_v2.md — Annual leave", prompt)
        self.assertIn("Employees receive 20 days of annual leave.", prompt)
        self.assertIn("Question: how much annual leave", prompt)


if __name__ == "__main__":
    unittest.main()
