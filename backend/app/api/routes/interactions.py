from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.chat import (
    SaveInteractionRequest,
    SaveInteractionResponse,
    UpdateCurrentInteractionRequest,
)
from app.schemas.interaction import InteractionState
from app.services.interaction_service import InteractionService, get_interaction_service


router = APIRouter(tags=["interactions"])


@router.get("/interaction/current", response_model=InteractionState)
def get_current_interaction(
    session_id: str = Query(..., min_length=3, max_length=100),
    service: InteractionService = Depends(get_interaction_service),
) -> InteractionState:
    return service.get_current_interaction(session_id)


@router.put("/interaction/current", response_model=InteractionState)
def update_current_interaction(
    payload: UpdateCurrentInteractionRequest,
    service: InteractionService = Depends(get_interaction_service),
) -> InteractionState:
    return service.update_current_interaction(payload.session_id, payload.interaction)


@router.post("/interaction/save", response_model=SaveInteractionResponse)
def save_interaction(
    payload: SaveInteractionRequest,
    db: Session = Depends(get_db),
    service: InteractionService = Depends(get_interaction_service),
) -> SaveInteractionResponse:
    interaction_id = service.save_current_interaction(payload.session_id, db)
    return SaveInteractionResponse(interaction_id=interaction_id, status="saved")


@router.get("/interaction/{interaction_id}", response_model=InteractionState)
def get_saved_interaction(
    interaction_id: int,
    db: Session = Depends(get_db),
    service: InteractionService = Depends(get_interaction_service),
) -> InteractionState:
    return service.get_saved_interaction(interaction_id, db)


@router.put("/interaction/{interaction_id}", response_model=InteractionState)
def update_saved_interaction(
    interaction_id: int,
    payload: InteractionState,
    db: Session = Depends(get_db),
    service: InteractionService = Depends(get_interaction_service),
) -> InteractionState:
    return service.update_saved_interaction(interaction_id, payload, db)
