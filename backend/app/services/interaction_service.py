from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.ai.graph import get_agent
from app.ai.session_store import get_session_store
from app.core.config import get_settings
from app.repositories.interaction_repo import InteractionRepository
from app.schemas.chat import ChatMessage, ChatRequest, ChatResponse
from app.schemas.interaction import InteractionState, ToolExecutionResult, ValidationState


class InteractionService:
    def __init__(self) -> None:
        settings = get_settings()
        self._session_store = get_session_store(ttl_minutes=settings.session_ttl_minutes)
        self._agent = get_agent()

    @staticmethod
    def _to_interaction_state(value: InteractionState | dict) -> InteractionState:
        if isinstance(value, InteractionState):
            return value
        return InteractionState(**value)

    @staticmethod
    def _to_tool_results(values: list[ToolExecutionResult | dict]) -> list[ToolExecutionResult]:
        result: list[ToolExecutionResult] = []
        for item in values:
            result.append(item if isinstance(item, ToolExecutionResult) else ToolExecutionResult(**item))
        return result

    @staticmethod
    def _to_validation(value: ValidationState | dict | None) -> ValidationState:
        if value is None:
            return ValidationState()
        if isinstance(value, ValidationState):
            return value
        return ValidationState(**value)

    def send_chat_message(self, payload: ChatRequest) -> ChatResponse:
        if not payload.message.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Message cannot be empty.",
            )

        session = self._session_store.get_or_create(payload.session_id)
        history = list(session.chat_history)
        history.append(ChatMessage(role="user", content=payload.message))

        graph_input = {
            "session_id": payload.session_id,
            "user_message": payload.message,
            "current_interaction": session.interaction,
            "chat_history": history,
            "tool_results": [],
        }
        try:
            graph_output = self._agent.invoke(graph_input)
        except Exception as exc:  # pragma: no cover - runtime safeguard
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Agent processing failed: {exc}",
            ) from exc

        tool_results = self._to_tool_results(graph_output.get("tool_results", []))
        current_interaction = self._to_interaction_state(graph_output.get("current_interaction", {}))
        last_updated_fields = graph_output.get("last_updated_fields", [])
        validation = self._to_validation(graph_output.get("validation"))
        assistant_message = graph_output.get(
            "assistant_message",
            "Interaction updated from your request.",
        )
        history.append(
            ChatMessage(
                role="assistant",
                content=assistant_message,
                tool_name=tool_results[0].tool_name if tool_results else None,
            )
        )

        tool_history = list(session.tool_history)
        tool_history.extend(tool_results)
        self._session_store.update(
            payload.session_id,
            interaction=current_interaction,
            chat_history=history,
            tool_history=tool_history,
        )

        return ChatResponse(
            assistant_message=assistant_message,
            tool_results=tool_results,
            current_interaction=current_interaction,
            last_updated_fields=last_updated_fields,
            validation=validation,
        )

    def get_current_interaction(self, session_id: str) -> InteractionState:
        session = self._session_store.get_or_create(session_id)
        return session.interaction

    def update_current_interaction(self, session_id: str, interaction: InteractionState) -> InteractionState:
        session = self._session_store.get_or_create(session_id)
        self._session_store.update(
            session_id=session_id,
            interaction=interaction,
            chat_history=session.chat_history,
            tool_history=session.tool_history,
        )
        return interaction

    def save_current_interaction(self, session_id: str, db: Session) -> int:
        session = self._session_store.get_or_create(session_id)
        repo = InteractionRepository(db)
        interaction_id = repo.save_interaction(
            session_id=session_id,
            state=session.interaction,
            chat_messages=session.chat_history,
        )
        updated_interaction = session.interaction.model_copy(update={"id": interaction_id}, deep=True)
        self._session_store.update(
            session_id=session_id,
            interaction=updated_interaction,
            chat_history=session.chat_history,
            tool_history=session.tool_history,
        )
        return interaction_id

    def get_saved_interaction(self, interaction_id: int, db: Session) -> InteractionState:
        repo = InteractionRepository(db)
        interaction = repo.get_interaction(interaction_id)
        if interaction is None:
            raise HTTPException(status_code=404, detail="Interaction not found.")
        return interaction

    def update_saved_interaction(
        self, interaction_id: int, payload: InteractionState, db: Session
    ) -> InteractionState:
        repo = InteractionRepository(db)
        interaction = repo.update_interaction(interaction_id, payload)
        if interaction is None:
            raise HTTPException(status_code=404, detail="Interaction not found.")
        return interaction


SERVICE: InteractionService | None = None


def get_interaction_service() -> InteractionService:
    global SERVICE
    if SERVICE is None:
        SERVICE = InteractionService()
    return SERVICE
