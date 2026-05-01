from fastapi.testclient import TestClient

from app.main import create_app
from app.schemas.chat import ChatResponse
from app.schemas.interaction import InteractionPatch, InteractionState, ToolExecutionResult, ValidationState
from app.services.interaction_service import get_interaction_service


class _FakeService:
    def send_chat_message(self, _payload):
        return ChatResponse(
            assistant_message="Updated interaction fields.",
            tool_results=[
                ToolExecutionResult(
                    tool_name="Log Interaction",
                    patch=InteractionPatch(hcp_name="Dr. Smith"),
                    updated_fields=["hcp_name"],
                    confidence=0.9,
                    warnings=[],
                )
            ],
            current_interaction=InteractionState(hcp_name="Dr. Smith"),
            last_updated_fields=["hcp_name"],
            validation=ValidationState(missing_fields=["date"], warnings=[], is_complete=False),
        )

    def get_current_interaction(self, _session_id: str):
        return InteractionState()

    def save_current_interaction(self, _session_id: str, _db):
        return 1

    def get_saved_interaction(self, _interaction_id: int, _db):
        return InteractionState(hcp_name="Dr. Saved")

    def update_saved_interaction(self, _interaction_id: int, payload: InteractionState, _db):
        return payload


def test_chat_endpoint_returns_response_payload() -> None:
    app = create_app()
    app.dependency_overrides[get_interaction_service] = lambda: _FakeService()
    client = TestClient(app)

    response = client.post(
        "/api/chat",
        json={"session_id": "demo-session", "message": "Met Dr. Smith today."},
    )
    body = response.json()

    assert response.status_code == 200
    assert body["assistant_message"] == "Updated interaction fields."
    assert body["current_interaction"]["hcp_name"] == "Dr. Smith"
