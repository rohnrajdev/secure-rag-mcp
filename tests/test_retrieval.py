import unittest

from secure_rag_mcp.retrieval import list_files, read_file


class TeamAccessTests(unittest.TestCase):
    def test_finance_list_uses_header_not_filename(self):
        names = list_files(team="finance")
        self.assertIn("employee_handbook.md", names)
        self.assertIn("finance_expense_policy.md", names)
        self.assertNotIn("hr_salary_bands.md", names)
        self.assertNotIn("hr_leave_policy_v2.md", names)

    def test_all_team_sees_only_company_wide_documents(self):
        names = list_files(team="all")
        self.assertIn("employee_handbook.md", names)
        self.assertNotIn("finance_expense_policy.md", names)
        self.assertNotIn("hr_salary_bands.md", names)

    def test_answer_key_is_not_a_document(self):
        self.assertNotIn("test_questions_all.md", list_files())
        with self.assertRaises(ValueError):
            read_file("test_questions_all.md")

    def test_restricted_file_looks_missing(self):
        missing = "no-such-file.md"
        with self.assertRaises(ValueError) as restricted:
            read_file("hr_salary_bands.md", team="finance")
        with self.assertRaises(ValueError) as absent:
            read_file(missing, team="finance")
        self.assertEqual(str(restricted.exception), str(absent.exception).replace(missing, "hr_salary_bands.md"))

    def test_unfiltered_list_is_for_indexing(self):
        names = list_files()
        self.assertIn("hr_salary_bands.md", names)
        self.assertIn("finance_expense_policy.md", names)
        self.assertNotIn("test_questions_all.md", names)
