from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import Lock

from app.schemas.chat import ChatMessage
from app.schemas.interaction import InteractionState, ToolExecutionResult


@dataclass
class SessionData:
    interaction: InteractionState = field(default_factory=InteractionState)
    chat_history: list[ChatMessage] = field(default_factory=list)
    tool_history: list[ToolExecutionResult] = field(default_factory=list)
    updated_at: datetime = field(default_factory=datetime.utcnow)


class InMemorySessionStore:
    def __init__(self, ttl_minutes: int = 180) -> None:
        self._ttl = timedelta(minutes=ttl_minutes)
        self._store: dict[str, SessionData] = {}
        self._lock = Lock()

    def _cleanup(self) -> None:
        now = datetime.utcnow()
        expired = [
            session_id
            for session_id, data in self._store.items()
            if now - data.updated_at > self._ttl
        ]
        for session_id in expired:
            self._store.pop(session_id, None)

    def get_or_create(self, session_id: str) -> SessionData:
        with self._lock:
            self._cleanup()
            data = self._store.get(session_id)
            if data is None:
                data = SessionData()
                self._store[session_id] = data
            data.updated_at = datetime.utcnow()
            return data

    def update(
        self,
        session_id: str,
        interaction: InteractionState,
        chat_history: list[ChatMessage],
        tool_history: list[ToolExecutionResult],
    ) -> None:
        with self._lock:
            self._store[session_id] = SessionData(
                interaction=interaction,
                chat_history=chat_history,
                tool_history=tool_history,
                updated_at=datetime.utcnow(),
            )


SESSION_STORE: InMemorySessionStore | None = None


def get_session_store(ttl_minutes: int = 180) -> InMemorySessionStore:
    global SESSION_STORE
    if SESSION_STORE is None:
        SESSION_STORE = InMemorySessionStore(ttl_minutes=ttl_minutes)
    return SESSION_STORE
