import unittest
from unittest.mock import MagicMock, patch

from secure_rag_mcp.agent import answer_question

_HIT = {
    "file": "hr_leave_policy_v2.md",
    "chunk": 4,
    "section": "Annual leave",
    "distance": 0.12,
    "text": "Employees receive 20 days of annual leave.",
}


def _reply(text: str):
    message = MagicMock()
    message.content = text
    return message


class AnswerQuestionTests(unittest.TestCase):
    @patch("secure_rag_mcp.agent.vectorstore.search", return_value=[])
    @patch("secure_rag_mcp.agent._chat")
    def test_empty_results_rewrite_once_then_refuse(self, chat, search):
        chat.return_value.invoke.return_value = _reply("paid annual leave allowance")

        result = answer_question("anything")

        self.assertEqual(result, {"answer": "I don't know.", "citations": []})
        self.assertEqual(search.call_count, 2)
        self.assertEqual(chat.return_value.invoke.call_count, 1)
        self.assertIn("Rewrite this search query", chat.return_value.invoke.call_args.args[0])

    @patch("secure_rag_mcp.agent.vectorstore.search")
    @patch("secure_rag_mcp.agent._chat")
    def test_greeting_skips_search(self, chat, search):
        result = answer_question("hello")
        self.assertEqual(result, {"answer": "I don't know.", "citations": []})
        search.assert_not_called()
        chat.assert_not_called()

    @patch("secure_rag_mcp.agent._chat")
    @patch("secure_rag_mcp.agent.vectorstore.search", return_value=[_HIT])
    def test_cites_retrieved_chunks(self, search, chat):
        chat.return_value.invoke.side_effect = [
            _reply("yes"),
            _reply("Employees receive 20 days [1]."),
        ]

        result = answer_question("how much annual leave", team="hr")

        self.assertEqual(result["answer"], "Employees receive 20 days [1].")
        self.assertEqual(result["citations"][0]["file"], "hr_leave_policy_v2.md")
        self.assertEqual(result["citations"][0]["n"], 1)
        self.assertEqual(search.call_args.kwargs["team"], "hr")
        answer_prompt = chat.return_value.invoke.call_args_list[1].args[0]
        self.assertIn("[1] hr_leave_policy_v2.md — Annual leave", answer_prompt)
        self.assertIn("Question: how much annual leave", answer_prompt)

    @patch("secure_rag_mcp.agent.vectorstore.search")
    @patch("secure_rag_mcp.agent._chat")
    def test_irrelevant_hit_is_rewritten_once(self, chat, search):
        search.side_effect = [[{"file": "handbook.md", "chunk": 1, "section": None, "text": "coffee"}], [_HIT]]
        chat.return_value.invoke.side_effect = [
            _reply("no"),
            _reply("annual leave days"),
            _reply("yes"),
            _reply("Employees receive 20 days [1]."),
        ]

        result = answer_question("leave")

        self.assertEqual(result["answer"], "Employees receive 20 days [1].")
        self.assertEqual(search.call_count, 2)
        self.assertEqual(search.call_args_list[1].args[0], "annual leave days")
        self.assertEqual(chat.return_value.invoke.call_count, 4)

    @patch("secure_rag_mcp.agent._chat")
    @patch("secure_rag_mcp.agent.vectorstore.search")
    def test_omitted_figure_is_added_from_the_same_section(self, search, chat):
        search.return_value = [
            {
                "file": "employee_handbook.md",
                "chunk": 1,
                "section": "5.4 Home Office Support",
                "text": "The stipend is 500 USD. Internet costs are reimbursed up to 30 USD per month.",
            }
        ]
        chat.return_value.invoke.side_effect = [
            _reply("yes"),
            _reply("The stipend is 500 USD."),
        ]

        result = answer_question("How much is the home office stipend?")

        self.assertIn("500", result["answer"])
        self.assertIn("30 USD per month", result["answer"])
        self.assertEqual(chat.return_value.invoke.call_count, 2)


if __name__ == "__main__":
    unittest.main()
