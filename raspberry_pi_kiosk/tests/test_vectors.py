"""Exercise the pinned vector store without downloading a model or contacting a provider."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from public_knowledge import PublicKnowledge


class FixtureEmbedding:
    def __call__(self, input):
        return [[float("fee" in text.lower()), float("library" in text.lower()), 0.1] for text in input]


@unittest.skipUnless(importlib.util.find_spec("chromadb"), "optional ChromaDB not installed")
class VectorIntegration(unittest.TestCase):
    def test_persistent_add_update_delete(self):
        import chromadb
        from chromadb.config import Settings

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            faq = root / "department_faq.txt"
            faq.write_text("Pay fees at the accounts office.\n\nLibrary opening hours.", encoding="utf-8")
            store = PublicKnowledge(root, root / "vectors", names=[faq.name], use_vectors=True)
            client = chromadb.PersistentClient(path=str(store.persist_dir),
                                                settings=Settings(anonymized_telemetry=False))
            store.collection = client.get_or_create_collection(
                "kiosk_public_v2", metadata={"hnsw:space": "cosine"}, embedding_function=FixtureEmbedding()
            )
            self.assertIn("accounts", store.search("Where can I pay fees?")[0].text)
            self.assertFalse(store._unavailable)
            self.assertEqual(store.collection.count(), 2)
            first = set(store.collection.get(include=[])["ids"])
            faq.write_text("Pay fees at the finance counter.\n\nLibrary opening hours.", encoding="utf-8")
            store.refresh()
            self.assertIn("finance", store.search("Where can I pay fees?")[0].text)
            self.assertFalse(store._unavailable)
            self.assertEqual(len(first & set(store.collection.get(include=[])["ids"])), 1)
            faq.unlink()
            store.refresh()
            self.assertEqual(store.search("fees"), [])
            self.assertEqual(store.collection.count(), 0)
            self.assertFalse(store._unavailable)
