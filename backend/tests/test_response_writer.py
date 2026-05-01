from __future__ import annotations

from typing import Any

from app.ai.graph import InteractionAgent, _extract_text_content
from app.schemas.interaction import InteractionState


class _FailingStructuredModel:
    def invoke(self, _messages: Any) -> Any:
        raise RuntimeError("structured output failed")


class _FallbackReply:
    def __init__(self, content: Any) -> None:
        self.content = content


class _FakeLLM:
    def with_structured_output(self, _schema: Any) -> _FailingStructuredModel:
        return _FailingStructuredModel()

    def invoke(self, _messages: Any) -> _FallbackReply:
        return _FallbackReply("Interaction logged successfully. Missing date.")


class _FailingRouterLLM:
    def with_structured_output(self, _schema: Any) -> _FailingStructuredModel:
        return _FailingStructuredModel()


def test_extract_text_content_handles_list_payload() -> None:
    payload = _FallbackReply([{"text": "Line one."}, {"content": "Line two."}])
    assert _extract_text_content(payload) == "Line one. Line two."


def test_response_writer_falls_back_to_plain_text_when_structured_fails() -> None:
    agent = object.__new__(InteractionAgent)

    state = {
        "user_message": "Met Dr. Smith today.",
        "current_interaction": InteractionState(hcp_name="Dr. Smith"),
        "tool_results": [],
        "last_updated_fields": ["hcp_name"],
    }

    result = InteractionAgent.response_writer(agent, state)
    assert "Updated fields: HCP Name." in result["assistant_message"]
    assert "Status: Complete." in result["assistant_message"]


def test_intent_router_falls_back_when_structured_router_fails() -> None:
    agent = object.__new__(InteractionAgent)
    agent.primary_llm = _FailingRouterLLM()

    state = {
        "user_message": "Suggest follow-up actions for this interaction.",
        "current_interaction": InteractionState(),
    }
    result = InteractionAgent.intent_router(agent, state)
    assert result["intent"].tool_name == "suggest_followup_actions"
