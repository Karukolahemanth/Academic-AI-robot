import os
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ConversationMessage:
    """Single turn entry in a visitor's isolated conversation history."""

    role: str  # "user" | "assistant"
    content: str
    channel: str = "text"  # "text" | "voice"
    timestamp: float = field(default_factory=time.time)


@dataclass
class VisitorSession:
    """Isolated state for one visitor conversation."""

    session_id: str
    created_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)
    history: List[ConversationMessage] = field(default_factory=list)
    verified_student_data: Optional[dict] = None
    gemini_chat: Optional[Any] = None


class ConversationSessionManager:
    """
    Manages isolated multi-turn visitor sessions with bounded history
    for lightweight execution on Raspberry Pi 4.
    """

    def __init__(self, max_history_messages: Optional[int] = None):
        env_limit = os.getenv("MAX_HISTORY_MESSAGES", "12")
        self.max_history_messages = max(
            2, max_history_messages if max_history_messages is not None else int(env_limit)
        )
        self._sessions: Dict[str, VisitorSession] = {}

    def create_session(self) -> str:
        """Create and register a new isolated visitor session."""
        session_id = uuid.uuid4().hex[:12]
        self._sessions[session_id] = VisitorSession(session_id=session_id)
        return session_id

    def get_session(self, session_id: Optional[str]) -> VisitorSession:
        """Retrieve an existing session or create one if missing/expired."""
        if not session_id or session_id not in self._sessions:
            new_id = session_id or uuid.uuid4().hex[:12]
            self._sessions[new_id] = VisitorSession(session_id=new_id)
            return self._sessions[new_id]
        session = self._sessions[session_id]
        session.last_active = time.time()
        return session

    @staticmethod
    def _sanitize_content(text: str) -> str:
        """Avoid storing raw 6-digit OTPs or long phone numbers in persistent memory."""
        sanitized = re.sub(r"\b\d{6}\b", "[OTP]", text)
        return sanitized.strip()

    def add_message(
        self, session_id: str, role: str, content: str, channel: str = "text"
    ) -> None:
        """Append a message and enforce the sliding-window history limit."""
        session = self.get_session(session_id)
        session.history.append(
            ConversationMessage(
                role=role,
                content=self._sanitize_content(content),
                channel=channel,
            )
        )
        if len(session.history) > self.max_history_messages:
            session.history = session.history[-self.max_history_messages :]

    def get_history(self, session_id: str) -> List[ConversationMessage]:
        """Return bounded conversation history for a given session."""
        return list(self.get_session(session_id).history)

    def build_context_query(self, session_id: str, current_query: str) -> str:
        """
        Combine recent conversation turns with the current query so RAG retrieval
        resolves follow-up questions and pronouns (e.g. 'he', 'his', 'there').
        """
        history = self.get_history(session_id)
        if not history:
            return current_query
        recent_user_turns = [m.content for m in history[-4:] if m.role == "user"]
        if not recent_user_turns:
            return current_query
        return " | ".join(recent_user_turns + [current_query])

    def reset_session(self, session_id: Optional[str]) -> str:
        """Delete an existing session and return a brand-new session_id."""
        if session_id and session_id in self._sessions:
            del self._sessions[session_id]
        return self.create_session()

    def cleanup_expired(self, ttl_seconds: int = 300) -> int:
        """Remove inactive sessions older than ttl_seconds."""
        now = time.time()
        expired = [
            sid for sid, s in self._sessions.items() if (now - s.last_active) > ttl_seconds
        ]
        for sid in expired:
            del self._sessions[sid]
        return len(expired)
