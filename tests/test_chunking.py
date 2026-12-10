import unittest

from secure_rag_mcp.chunking import chunk_document
from secure_rag_mcp.retrieval import DOCS_DIR


class ChunkDocumentTests(unittest.TestCase):
    def test_leave_policy_chunks_keep_header_metadata(self):
        text = (DOCS_DIR / "hr_leave_policy_v2.md").read_text(encoding="utf-8")
        chunks = chunk_document("hr_leave_policy_v2.md", text, "hash")

        self.assertGreater(len(chunks), 0)
        for chunk in chunks:
            self.assertEqual(chunk.metadata["team"], "hr")
            self.assertEqual(chunk.metadata["date"], "2026-01-15")
            self.assertEqual(chunk.metadata["version"], "2.0")
            self.assertEqual(chunk.metadata["doc_id"], "hr-leave-policy")
            self.assertNotIn("team: hr", chunk.page_content)
            self.assertNotIn("doc_id:", chunk.page_content)

        sections = {chunk.metadata.get("h2") for chunk in chunks}
        self.assertIn("Annual Leave", sections)
