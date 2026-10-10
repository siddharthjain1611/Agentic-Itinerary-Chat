"""Conversation session store.

The chat endpoint is multi-turn: a user says "trip to Tokyo", then "3 days with
my family", then "food and culture". Each message alone is incomplete, so the
extracted slots have to accumulate across turns until the request is plannable.

Deliberately in-memory with a TTL and a hard cap: this is a single-process
server and the point is to demonstrate turn-merging, not to ship persistence.
The interface (`SessionStore`) is what a Redis backend would slot into.
"""

from __future__ import annotations

import threading
import time
import uuid
from typing import Dict, List, Optional

# A session is forgotten this long after its last message.
TTL_SECONDS = 60 * 60 * 2

# Bound memory if a client leaks sessions. Oldest are evicted first.
MAX_SESSIONS = 1000


class Session:
    """Accumulated slot state for one conversation."""

    __slots__ = ("id", "created_at", "last_seen", "facts", "messages")

    def __init__(self, sid: str):
        self.id = sid
        self.created_at = time.time()
        self.last_seen = self.created_at
        self.facts: Dict[str, object] = {}
        self.messages: List[dict] = []

    def is_expired(self, now: float) -> bool:
        return (now - self.last_seen) > TTL_SECONDS

    def merge(self, extracted: Dict[str, object]) -> None:
        """Later turns override earlier ones, but never erase a known value.

        `overwrite` is how "actually make it 5 days" works: a later turn that
        names a field replaces the previous one. Absent fields are left alone.
        """
        for key, value in extracted.items():
            if value is None or value == [] or value == "":
                continue
            self.facts[key] = value


class SessionStore:
    def __init__(self) -> None:
        self._sessions: Dict[str, Session] = {}
        self._lock = threading.Lock()

    def get(self, sid: Optional[str]) -> Session:
        now = time.time()
        with self._lock:
            self._evict_expired(now)
            if sid and sid in self._sessions:
                s = self._sessions[sid]
                s.last_seen = now
                return s
            new_sid = sid or str(uuid.uuid4())
            s = Session(new_sid)
            self._sessions[new_sid] = s
            self._evict_overflow()
            return s

    def _evict_expired(self, now: float) -> None:
        for sid in [s.id for s in self._sessions.values() if s.is_expired(now)]:
            self._sessions.pop(sid, None)

    def _evict_overflow(self) -> None:
        if len(self._sessions) <= MAX_SESSIONS:
            return
        ordered = sorted(self._sessions.values(), key=lambda s: s.last_seen)
        for s in ordered[: len(self._sessions) - MAX_SESSIONS]:
            self._sessions.pop(s.id, None)

    def reset(self, sid: str) -> None:
        with self._lock:
            self._sessions.pop(sid, None)

    def __len__(self) -> int:
        return len(self._sessions)


store = SessionStore()