import unittest
from unittest.mock import MagicMock, patch

from langchain_core.documents import Document

from secure_rag_mcp.vectorstore import index_documents, search


class SearchMetadataTests(unittest.TestCase):
    def test_chunk_comes_from_id_when_metadata_has_none(self):
        doc = Document(
            page_content="Employees receive 24 days of paid annual leave.",
            metadata={"file": "hr_leave_policy_v2.md", "hash": "abc"},
            id="hr_leave_policy_v2.md::0",
        )
        store = MagicMock()
        store.get.return_value = {"ids": ["hr_leave_policy_v2.md::0"]}
        store.similarity_search_with_score.return_value = [(doc, 0.21)]

        with patch("secure_rag_mcp.vectorstore.get_store", return_value=store):
            hits = search("annual leave", top_k=1)

        self.assertEqual(hits[0]["file"], "hr_leave_policy_v2.md")
        self.assertEqual(hits[0]["chunk"], 0)
        self.assertIsNone(hits[0]["section"])
        self.assertEqual(store.similarity_search_with_score.call_args.kwargs["k"], 16)

    def test_rerank_prefers_query_words_over_nearer_chunk(self):
        nearer = Document(
            page_content="The cafeteria serves coffee.",
            metadata={"file": "handbook.md", "chunk": 1},
            id="handbook.md::1",
        )
        relevant = Document(
            page_content="Employees receive 24 days of paid annual leave.",
            metadata={
                "file": "hr_leave_policy_v2.md",
                "chunk": 0,
                "h2": "Annual Leave",
                "team": "hr",
                "date": "2026-01-15",
                "version": "2.0",
            },
            id="hr_leave_policy_v2.md::0",
        )
        store = MagicMock()
        store.get.return_value = {"ids": ["handbook.md::1"]}
        store.similarity_search_with_score.return_value = [(nearer, 0.05), (relevant, 0.4)]

        with patch("secure_rag_mcp.vectorstore.get_store", return_value=store):
            hits = search("annual leave", top_k=1)

        self.assertEqual(hits[0]["file"], "hr_leave_policy_v2.md")
        self.assertEqual(hits[0]["team"], "hr")
        self.assertEqual(hits[0]["date"], "2026-01-15")
        self.assertEqual(hits[0]["version"], "2.0")
        self.assertEqual(hits[0]["section"], "Annual Leave")

    def test_team_filter_drops_other_teams(self):
        hr_doc = Document(
            page_content="Salary band details for HR.",
            metadata={"file": "hr_salary_bands.md", "chunk": 0, "team": "hr"},
            id="hr_salary_bands.md::0",
        )
        shared = Document(
            page_content="Office hours are 9:30 to 18:00.",
            metadata={"file": "all_office_holiday_list.md", "chunk": 0, "team": "all"},
            id="all_office_holiday_list.md::0",
        )
        store = MagicMock()
        store.get.return_value = {"ids": ["hr_salary_bands.md::0"]}
        store.similarity_search_with_score.return_value = [(hr_doc, 0.1), (shared, 0.2)]

        with patch("secure_rag_mcp.vectorstore.get_store", return_value=store):
            hits = search("salary hours", top_k=3, team="finance")

        self.assertEqual([hit["file"] for hit in hits], ["all_office_holiday_list.md"])
        self.assertEqual(
            store.similarity_search_with_score.call_args.kwargs["filter"],
            {"$or": [{"team": "all"}, {"team": "finance"}]},
        )

    def test_missing_team_is_reindexed(self):
        store = MagicMock()
        store.get.side_effect = [
            {"ids": ["a.md::0"], "metadatas": [{"file": "a.md"}]},
            {"ids": ["a.md::0"], "metadatas": [{"file": "a.md", "hash": "h", "chunk": 0}]},
        ]
        chunk = Document(page_content="body", metadata={})

        with (
            patch("secure_rag_mcp.vectorstore.get_store", return_value=store),
            patch("secure_rag_mcp.vectorstore.list_files", return_value=["a.md"]),
            patch("secure_rag_mcp.vectorstore.read_file", return_value="text"),
            patch("secure_rag_mcp.vectorstore._hash", return_value="h"),
            patch("secure_rag_mcp.vectorstore.chunk_document", return_value=[chunk]),
        ):
            stats = index_documents()

        store.delete.assert_called_once_with(ids=["a.md::0"])
        store.add_documents.assert_called_once()
        self.assertEqual(stats["indexed"], ["a.md"])
        self.assertEqual(stats["skipped"], [])

    def test_heading_outranks_a_repeated_word(self):
        noisy = Document(
            page_content="investigation " * 6 + "See the handbook.",
            metadata={"file": "employee_handbook.md", "chunk": 1, "h2": "Conduct", "team": "all"},
            id="employee_handbook.md::1",
        )
        specific = Document(
            page_content="HR must complete it within 10 working days.",
            metadata={
                "file": "hr_disciplinary_process.md",
                "chunk": 2,
                "h2": "Investigation",
                "team": "hr",
                "doc_id": "hr-disciplinary-process",
                "version": "1.2",
            },
            id="hr_disciplinary_process.md::2",
        )
        store = MagicMock()
        store.get.return_value = {"ids": ["employee_handbook.md::1"]}
        store.similarity_search_with_score.return_value = [(noisy, 0.1), (specific, 0.5)]

        with patch("secure_rag_mcp.vectorstore.get_store", return_value=store):
            hits = search("How long does HR have to complete an investigation?", top_k=1)

        self.assertEqual(hits[0]["file"], "hr_disciplinary_process.md")

    def test_older_version_of_the_same_document_is_dropped(self):
        old = Document(
            page_content="Employees receive 20 days of paid annual leave.",
            metadata={
                "file": "hr_leave_policy_v1.md",
                "chunk": 0,
                "h2": "Annual Leave",
                "team": "hr",
                "doc_id": "hr-leave-policy",
                "version": "1.0",
            },
            id="hr_leave_policy_v1.md::0",
        )
        current = Document(
            page_content="Employees receive 24 days of paid annual leave.",
            metadata={
                "file": "hr_leave_policy_v2.md",
                "chunk": 0,
                "h2": "Annual Leave",
                "team": "hr",
                "doc_id": "hr-leave-policy",
                "version": "2.0",
            },
            id="hr_leave_policy_v2.md::0",
        )
        store = MagicMock()
        store.get.return_value = {"ids": ["hr_leave_policy_v1.md::0"]}
        store.similarity_search_with_score.return_value = [(old, 0.1), (current, 0.2)]

        with patch("secure_rag_mcp.vectorstore.get_store", return_value=store):
            hits = search("annual leave", top_k=2, team="hr")

        self.assertEqual([hit["file"] for hit in hits], ["hr_leave_policy_v2.md"])

    def test_matching_neighbor_section_is_kept(self):
        escalation = Document(
            page_content="If a Severity 1 alert is not acknowledged within 10 minutes, it escalates to the engineering manager.",
            metadata={
                "file": "all_incident_runbook.md",
                "chunk": 2,
                "h2": "Escalation",
                "team": "all",
                "doc_id": "all-incident-runbook",
                "version": "2.0",
            },
            id="all_incident_runbook.md::2",
        )
        response = Document(
            page_content="For Severity 1, the on-call engineer must acknowledge within 5 minutes.",
            metadata={
                "file": "all_incident_runbook.md",
                "chunk": 1,
                "h2": "Response Times",
                "team": "all",
                "doc_id": "all-incident-runbook",
                "version": "2.0",
            },
            id="all_incident_runbook.md::1",
        )
        store = MagicMock()
        store.get.return_value = {"ids": ["all_incident_runbook.md::2"]}
        store.similarity_search_with_score.return_value = [(escalation, 0.2), (response, 0.4)]

        with patch("secure_rag_mcp.vectorstore.get_store", return_value=store):
            hits = search("When does a Severity 1 incident escalate if no one acknowledges it?", top_k=1)

        self.assertEqual(
            [hit["section"] for hit in hits],
            ["Escalation", "Response Times"],
        )
