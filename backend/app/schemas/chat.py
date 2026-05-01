from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.interaction import InteractionState, ToolExecutionResult, ValidationState


class ChatMessage(BaseModel):
    role: str
    content: str
    tool_name: str | None = None


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=3, max_length=100)
    message: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    assistant_message: str
    tool_results: list[ToolExecutionResult]
    current_interaction: InteractionState
    last_updated_fields: list[str]
    validation: ValidationState


class SaveInteractionRequest(BaseModel):
    session_id: str = Field(..., min_length=3, max_length=100)


class SaveInteractionResponse(BaseModel):
    interaction_id: int
    status: str = "saved"


class UpdateCurrentInteractionRequest(BaseModel):
    session_id: str = Field(..., min_length=3, max_length=100)
    interaction: InteractionState
