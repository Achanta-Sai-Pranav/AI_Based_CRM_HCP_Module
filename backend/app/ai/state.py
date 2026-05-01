from __future__ import annotations

from typing import Literal, TypedDict

from pydantic import BaseModel, Field

from app.schemas.chat import ChatMessage
from app.schemas.interaction import InteractionState, ToolExecutionResult, ValidationState


ToolName = Literal[
    "log_interaction",
    "edit_interaction",
    "suggest_followup_actions",
    "manage_materials_samples",
    "summarize_interaction",
    "draft_followup_email",
    "validate_interaction_completeness",
]


class IntentDecision(BaseModel):
    tool_name: ToolName
    rationale: str = Field(default="")
    use_context_model: bool = False


class AgentState(TypedDict, total=False):
    session_id: str
    user_message: str
    current_interaction: InteractionState
    chat_history: list[ChatMessage]
    intent: IntentDecision
    tool_results: list[ToolExecutionResult]
    assistant_message: str
    last_updated_fields: list[str]
    validation: ValidationState
