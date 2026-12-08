import unittest
from unittest.mock import MagicMock, patch

from langchain_core.documents import Document

from secure_rag_mcp.vectorstore import search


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
