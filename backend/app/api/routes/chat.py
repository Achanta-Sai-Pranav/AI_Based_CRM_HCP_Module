from __future__ import annotations

from fastapi import APIRouter, Depends

from app.schemas.chat import ChatRequest, ChatResponse
from app.services.interaction_service import InteractionService, get_interaction_service


router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def send_chat_message(
    payload: ChatRequest,
    service: InteractionService = Depends(get_interaction_service),
) -> ChatResponse:
    return service.send_chat_message(payload)
