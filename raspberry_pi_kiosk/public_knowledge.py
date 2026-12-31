"""Retrieval from explicitly published kiosk files. The vector index is a cache only."""
import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

from assistant_policy import contains_identifier, normalize, requires_private_entry

_ALIASES = {
    "pay": "fee", "payment": "fee", "paying": "fee", "tuition": "fee", "fees": "fee",
    "exam": "examination", "labs": "lab", "laboratory": "lab", "schedule": "timetable",
    "attend": "attendance", "bonafied": "bonafide", "absence": "leave",
    "mentoring": "mentor", "mentorship": "mentor",
    "meet": "meeting", "required": "minimum", "requirement": "minimum", "shortfall": "shortage",
}
_STOP = set("""
a an the of in on off for or and my from to by me your at that this with as it its
there he she her his them their i am is are was be does do have has can could would
should will must need want please help where when why how which what who whom give
tell about get find go ask show know any here also if us more may much do you take
there these those they available today next some information details explain latest now
issue inquiry visit first assigned general currently any provide handled need usually open
""".split())


def terms(text):
    text = re.sub(r"\bbona fide\b", "bonafide", text.casefold())
    words = set()
    for word in re.findall(r"[a-z0-9]+", text):
        if word in _STOP or len(word) < 2:
            continue
        if word.endswith("s") and len(word) > 4 and not word.endswith("ss"):
            word = word[:-1]
        words.add(_ALIASES.get(word, word))
    if "attendance" in words and words & {"rule", "policy", "percentage"}:
        words.add("minimum")
    if re.fullmatch(r"(?:tell me about|describe|about|what is) (?:this |the |your )?department[?. ]*", text):
        words.add("overview")
    return words


@dataclass(frozen=True)
class Passage:
    text: str
    source: str
    key: str
    words: frozenset


def _passages(path, raw):
    section = ""
    for paragraph in re.split(r"\n\s*\n", raw):
        body = []
        for line in paragraph.splitlines():
            line = line.strip()
            heading = re.match(r"^(?:#{1,6}\s+|\d+\.\s+)(.+)", line)
            if heading:
                section = heading[1].strip()
            elif line and not line.endswith("Kiosk Knowledge Base"):
                body.append(line)
        if not body:
            continue
        # One routing rule per passage so a fees question cannot read out every office.
        for part in re.split(r"(?:^|\n)[*•-]\s+", "\n".join(body)):
            text = normalize(part)
            if not text or len(text) > 900 or contains_identifier(text):
                continue
            source = section or path.stem.replace("_", " ").capitalize()
            key = hashlib.sha256(text.encode("utf-8")).hexdigest()
            words = terms(text)
            if section == "Department Overview":
                words.add("overview")
            yield Passage(text, source[:72], key, frozenset(words))


def read_public_files(directory, names):
    index = {}
    for name in names:
        path = directory / name
        if not name or Path(name).name != name or path.suffix.lower() not in (".txt", ".md"):
            continue
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 512_000:
                continue
            raw = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            continue
        # Publication is opt-in. Drop an entire file on signs of accidental private content.
        if contains_identifier(raw) or contains_identifier(name) or re.search(
            r"\b(?:student[_ ]?name|father_phone|mother_phone|proctor observations?|verification_token|"
            r"api[_ ]?key|password|date of birth|internal_marks|attendance_percentage|"
            r"full[_ ]name|phone_number|roll_number|parent_phone)\b|"
            r"\b(?:marks|cgpa|sgpa|attendance|score|grade)\s*[:=,|]\s*[a-f0-9]\b|"
            r"\b(?:marks|cgpa|sgpa|attendance|score|grade)\s*[:=,|]\s*\d+", raw, re.I
        ):
            continue
        for passage in _passages(path, raw):
            index.setdefault(passage.key, passage)
    return index


def _answers_detail(query, text):
    """Reject topic matches which do not contain the kind of detail requested."""
    checks = (
        (r"\b(?:cost|price|amount|charges?|how much (?!leave|attendance))\b", r"₹|\b(?:inr|rupees?|rs)\b"),
        (r"\b(?:opening|closing|hours?|timings?|what time|deadline|due date)\b", r"\b(?:am|pm|hours?|deadline|date)\b|\d:\d"),
        (r"\b(?:phone|email|e-mail|contact number|telephone|call)\b", r"@|\d{6}"),
        (r"\b(?:name of|who is|who's) (?:the )?(?:hod|head|proctor)", r"\b(?:dr|prof|professor|mr|ms)\b"),
        (r"\b(?:where|location|room|floor|which block|address)\b", r"\b(?:block|room|floor|office|cell|building|counter)\b"),
        (r"\b(?:application form|documents?|paperwork)\b", r"\b(?:documents?|form|paperwork)\b"),
    )
    if re.search(r"\b(?:online|website|portal|link|refund|deadline|hostel|scholarship amount)\b", query, re.I):
        if not any(word in text.casefold() for word in re.findall(
                r"\b(?:online|website|portal|link|refund|deadline|hostel|scholarship amount)\b", query.casefold())):
            return False
    return all(not re.search(pattern, query, re.I) or re.search(evidence, text, re.I)
               for pattern, evidence in checks)


class PublicKnowledge:
    def __init__(self, directory, persist_dir, *, names=None, use_vectors=None):
        self.directory, self.persist_dir = Path(directory), Path(persist_dir)
        if names is None:
            names = os.getenv("KIOSK_PUBLIC_FILES", "department_faq.txt").split(",")
        self.names = [name.strip() for name in names if name.strip()]
        self.use_vectors = (os.getenv("KIOSK_VECTOR_SEARCH", "true").lower() == "true"
                            if use_vectors is None else use_vectors)
        self._lock = Lock()
        self.collection = None
        self.refresh()

    def refresh(self):
        with self._lock:
            self.passages = read_public_files(self.directory, self.names)
            self._dirty = True
            self._unavailable = False

    def _sync(self):
        if self.collection is None:
            import chromadb
            from chromadb.config import Settings
            client = chromadb.PersistentClient(path=str(self.persist_dir),
                                                settings=Settings(anonymized_telemetry=False))
            self.collection = client.get_or_create_collection(
                "kiosk_public_v2", metadata={"hnsw:space": "cosine"}
            )
        existing = set(self.collection.get(include=[])["ids"])
        stale = existing - self.passages.keys()
        if stale:
            self.collection.delete(ids=sorted(stale))
        missing = sorted(self.passages.keys() - existing)
        for start in range(0, len(missing), 64):
            keys = missing[start:start + 64]
            self.collection.upsert(ids=keys, documents=[self.passages[key].text for key in keys])
        self._dirty = False

    def _distances(self, query):
        if not self.use_vectors or self._unavailable:
            return {}
        try:
            if self._dirty:
                self._sync()
            if not self.passages:
                return {}
            result = self.collection.query(query_texts=[query], n_results=min(10, len(self.passages)),
                                           include=["distances"])
            return dict(zip(result["ids"][0], result["distances"][0]))
        except Exception:
            # A missing embedding model or index cannot disable the offline guide.
            self._unavailable = True
            return {}

    def search(self, query, limit=4):
        if not query or limit <= 0 or requires_private_entry(query):
            return []
        words = terms(query)
        if not words:
            return []
        # Snapshot public text first. If another request is loading embeddings,
        # keep the kiosk responsive by using the local word matches for this turn.
        passages = self.passages
        distances = {}
        if self._lock.acquire(blocking=False):
            try:
                distances = self._distances(query)
            finally:
                self._lock.release()
        ranked = []
        for key, passage in passages.items():
            if not _answers_detail(query.split(" | ")[-1], passage.text):
                continue
            shared = words & passage.words
            specific = shared - {"department", "information", "office", "contact", "student",
                                 "college", "academic", "day", "block", "room", "floor", "minimum"}
            distance = distances.get(key, 2)
            if not specific and distance > 0.23:
                continue
            if specific == {"hod"} and not re.search(r"\b(?:meet|visit|issue|reason|approval)", query, re.I):
                if not re.search(r"\b(?:dr|prof|professor|mr|ms|office|room)\b", passage.text, re.I):
                    continue
            # Resolve only IDs from the current reviewed files, never vector-store text.
            score = len(specific) * 3 + len(shared) + max(0, 1 - distance)
            ranked.append((score, passage))
        ranked.sort(key=lambda item: item[0], reverse=True)
        return [p for _, p in ranked[:min(limit, 6)]]
