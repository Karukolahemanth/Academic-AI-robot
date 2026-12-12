import os
from pathlib import Path
from typing import List, Tuple

try:
    import chromadb
except ImportError:
    chromadb = None

try:
    import google.generativeai as genai
except ImportError:
    genai = None


class AcademicRAGEngine:
    """
    Retrieval-Augmented Generation (RAG) engine using ChromaDB + Google Gemini API.
    Falls back gracefully to local keyword search if GEMINI_API_KEY is not configured.
    """

    def __init__(self, kb_dir: str = "knowledge_base", persist_dir: str = "chroma_db"):
        self.kb_dir = Path(kb_dir)
        self.persist_dir = Path(persist_dir)
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.model = None
        self.collection = None
        self._chunks: List[str] = []

        self._load_knowledge_base()
        self._init_chromadb()
        self._init_gemini()

    def _load_knowledge_base(self) -> None:
        if not self.kb_dir.exists():
            return
        for file_path in sorted(self.kb_dir.glob("*.txt")):
            text = file_path.read_text(encoding="utf-8")
            paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
            self._chunks.extend(paragraphs)

    def _init_chromadb(self) -> None:
        if chromadb is None or not self._chunks:
            return
        try:
            client = chromadb.PersistentClient(path=str(self.persist_dir))
            self.collection = client.get_or_create_collection(name="academic_kb")
            if self.collection.count() == 0:
                self.collection.add(
                    documents=self._chunks,
                    ids=[f"chunk_{i}" for i in range(len(self._chunks))],
                )
        except Exception:
            self.collection = None

    def _init_gemini(self) -> None:
        if genai is None or not self.api_key or self.api_key == "your_gemini_api_key_here":
            return
        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel("gemini-2.5-flash")
        except Exception:
            self.model = None

    def retrieve(self, query: str, top_k: int = 3) -> List[str]:
        if self.collection is not None:
            try:
                res = self.collection.query(query_texts=[query], n_results=min(top_k, len(self._chunks)))
                docs = res.get("documents", [[]])[0]
                if docs:
                    return docs
            except Exception:
                pass

        # Fallback: simple keyword overlap scoring
        q_words = set(query.lower().split())
        scored: List[Tuple[int, str]] = []
        for chunk in self._chunks:
            c_words = set(chunk.lower().split())
            scored.append((len(q_words & c_words), chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_k]]

    def ask(self, query: str, hod_status: dict) -> str:
        context_docs = self.retrieve(query)
        context_text = "\n\n".join(context_docs) if context_docs else "No institutional context found."
        avail_text = (
            f"HOD is currently {'AVAILABLE' if hod_status.get('is_available') else 'UNAVAILABLE'}. "
            f"Status message: {hod_status.get('status_message') or 'None'}."
        )

        if self.model is not None:
            prompt = (
                "You are the AI Academic Office Assistant Robot at the CSM Department, ANITS.\n"
                "Answer the visitor's question concisely (2-4 sentences), politely, and accurately.\n"
                "If the query does not require the HOD (e.g. fee receipt, bonafide, attendance), "
                "route them to the right office. If they need the HOD, guide them to use the Visitor Check-In tab.\n\n"
                f"Live HOD Status: {avail_text}\n\n"
                f"Institutional Knowledge:\n{context_text}\n\n"
                f"Visitor Question: {query}"
            )
            try:
                response = self.model.generate_content(prompt)
                return response.text.strip()
            except Exception as exc:
                return f"AI service error: {exc}\n\nRelevant info:\n{context_docs[0] if context_docs else ''}"

        # Offline / no-API-key fallback
        best = context_docs[0] if context_docs else "Please use the Visitor Check-In tab to log your visit."
        return f"{avail_text}\n\n[Knowledge Base Match]\n{best}"
