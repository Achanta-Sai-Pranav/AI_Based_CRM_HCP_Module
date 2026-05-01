from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.sqlalchemy_models import (
    ConversationMessage,
    HCPInteraction,
    InteractionAttendee,
    InteractionFollowUp,
    InteractionMaterial,
    InteractionSample,
)
from app.schemas.chat import ChatMessage
from app.schemas.interaction import InteractionState


class InteractionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _apply_state_to_model(self, model: HCPInteraction, state: InteractionState) -> None:
        model.hcp_name = state.hcp_name
        model.interaction_type = state.interaction_type
        model.interaction_date = state.date
        model.interaction_time = state.time
        model.topics_discussed = state.topics_discussed
        model.sentiment = state.sentiment
        model.outcomes = state.outcomes
        model.follow_up_email_draft = state.follow_up_email_draft
        model.conversation_summary = state.conversation_summary
        model.raw_input_json = state.raw_inputs
        model.extracted_entities_json = state.extracted_entities
        model.confidence_json = state.confidence.model_dump(mode="json")
        model.completeness_json = state.completeness.model_dump(mode="json")

        model.attendees = [InteractionAttendee(name=name, role=None) for name in state.attendees]
        model.materials = [
            InteractionMaterial(
                title=item.title,
                material_type=item.material_type,
                product_ref=item.product_ref,
                details=item.details,
            )
            for item in state.materials_shared
        ]
        model.samples = [
            InteractionSample(
                product_name=item.product_name,
                sample_identifier=item.sample_identifier,
                quantity=item.quantity,
                unit=item.unit,
                notes=item.notes,
            )
            for item in state.samples_distributed
        ]
        model.followups = [
            InteractionFollowUp(
                action_text=item.action_text,
                status=item.status,
                due_date=item.due_date,
                priority=item.priority,
            )
            for item in state.follow_up_actions
        ]

    def _model_to_state(self, model: HCPInteraction) -> InteractionState:
        return InteractionState(
            id=model.id,
            hcp_name=model.hcp_name,
            interaction_type=model.interaction_type,
            date=model.interaction_date,
            time=model.interaction_time,
            attendees=[item.name for item in model.attendees],
            topics_discussed=model.topics_discussed,
            materials_shared=[
                {
                    "title": item.title,
                    "material_type": item.material_type,
                    "product_ref": item.product_ref,
                    "details": item.details,
                }
                for item in model.materials
            ],
            samples_distributed=[
                {
                    "product_name": item.product_name,
                    "sample_identifier": item.sample_identifier,
                    "quantity": item.quantity,
                    "unit": item.unit,
                    "notes": item.notes,
                }
                for item in model.samples
            ],
            sentiment=model.sentiment,
            outcomes=model.outcomes,
            follow_up_email_draft=model.follow_up_email_draft,
            follow_up_actions=[
                {
                    "action_text": item.action_text,
                    "status": item.status,
                    "due_date": item.due_date,
                    "priority": item.priority,
                }
                for item in model.followups
            ],
            conversation_summary=model.conversation_summary,
            extracted_entities=model.extracted_entities_json or {},
            confidence=model.confidence_json or {},
            completeness=model.completeness_json or {},
            raw_inputs=model.raw_input_json or [],
        )

    def save_interaction(
        self,
        session_id: str,
        state: InteractionState,
        chat_messages: list[ChatMessage],
    ) -> int:
        interaction = HCPInteraction(session_id=session_id)
        self._apply_state_to_model(interaction, state)
        self.db.add(interaction)
        self.db.flush()

        for message in chat_messages:
            self.db.add(
                ConversationMessage(
                    session_id=session_id,
                    role=message.role,
                    content=message.content,
                    tool_name=message.tool_name,
                )
            )

        self.db.commit()
        self.db.refresh(interaction)
        return interaction.id

    def get_interaction(self, interaction_id: int) -> InteractionState | None:
        stmt = (
            select(HCPInteraction)
            .where(HCPInteraction.id == interaction_id)
            .options(
                selectinload(HCPInteraction.attendees),
                selectinload(HCPInteraction.materials),
                selectinload(HCPInteraction.samples),
                selectinload(HCPInteraction.followups),
            )
        )
        model = self.db.execute(stmt).scalar_one_or_none()
        if model is None:
            return None
        return self._model_to_state(model)

    def update_interaction(self, interaction_id: int, state: InteractionState) -> InteractionState | None:
        stmt = (
            select(HCPInteraction)
            .where(HCPInteraction.id == interaction_id)
            .options(
                selectinload(HCPInteraction.attendees),
                selectinload(HCPInteraction.materials),
                selectinload(HCPInteraction.samples),
                selectinload(HCPInteraction.followups),
            )
        )
        model = self.db.execute(stmt).scalar_one_or_none()
        if model is None:
            return None
        self._apply_state_to_model(model, state)
        self.db.commit()
        self.db.refresh(model)
        return self._model_to_state(model)
