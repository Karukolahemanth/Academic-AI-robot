"""Bounded visitor memory. Gemini has no separate transcript or saved conversation ID."""
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from threading import RLock
from typing import Dict, List, Optional

from assistant_policy import contains_identifier, normalize, requires_private_entry


@dataclass(frozen=True)
class ConversationMessage:
    role: str
    content: str
    channel: str = "text"
    timestamp: float = field(default_factory=time.time)


@dataclass
class VisitorSession:
    session_id: str
    last_active: float = field(default_factory=time.monotonic)
    history: List[ConversationMessage] = field(default_factory=list)
    topic: str = ""
    source: str = ""


# Carry only one relevant topic forward. A new subject starts a separate search.
def is_followup(text):
    if re.search(r"\b(?:this|that|their) (?:department|office|college|university)\b", text, re.I):
        return False
    return bool(re.search(
        r"\b(?:he|him|his|she|her|they|them|their|there|that|those|it|its|these|this|the same)\b|"
        r"^(?:and |what about )?(?:where|when|which (?:room|floor|block)|what time|who|how much)[?!. ]*$",
        text, re.I
    ))


class ConversationSessionManager:
    def __init__(self, max_history_messages: Optional[int] = None):
        try:
            limit = int(os.getenv("MAX_HISTORY_MESSAGES", "12")) if max_history_messages is None else max_history_messages
        except ValueError:
            limit = 12
        self.max_history_messages = min(40, max(2, limit))
        self._sessions: Dict[str, VisitorSession] = {}
        self._lock = RLock()

    def create_session(self):
        with self._lock:
            sid = uuid.uuid4().hex
            self._sessions[sid] = VisitorSession(sid)
            return sid

    def active_session(self, session_id):
        with self._lock:
            return self._sessions.get(session_id)

    def get_session(self, session_id):
        """Only a deliberate new conversation may allocate a session."""
        return self.active_session(session_id or self.create_session())

    def get_history(self, session_id):
        with self._lock:
            session = self.active_session(session_id)
            return list(session.history) if session else []

    def add_message(self, session_id, role, content, channel="text"):
        content = normalize(content)
        if contains_identifier(content) or (role == "user" and requires_private_entry(content)):
            return
        with self._lock:
            session = self.active_session(session_id)
            if not session:
                return
            session.last_active = time.monotonic()
            session.history.append(ConversationMessage(role, content[:1200], channel))
            del session.history[:-self.max_history_messages]

    def complete_turn(self, sid, question, reply, channel, topic, source):
        """Publish a whole turn only if the visitor was still present when it finished."""
        if requires_private_entry(question) or contains_identifier(reply):
            return False
        with self._lock:
            session = self.active_session(sid)
            if session is None:
                return False
            self.add_message(sid, "user", question, channel)
            self.add_message(sid, "assistant", reply, channel)
            session.topic = topic[:500]
            session.source = source
            return True

    def build_context_query(self, session_id, current_query):
        with self._lock:
            session = self.active_session(session_id)
            topic = session.topic if session else ""
        if topic and topic != current_query and is_followup(current_query):
            return f"{topic} | {current_query}"
        return current_query

    def reset_session(self, session_id):
        with self._lock:
            self._sessions.pop(session_id, None)
            return self.create_session()

    def cleanup_expired(self, ttl_seconds=300):
        with self._lock:
            cutoff = time.monotonic() - ttl_seconds
            expired = [sid for sid, s in self._sessions.items() if s.last_active < cutoff]
            for sid in expired:
                del self._sessions[sid]
            return len(expired)
