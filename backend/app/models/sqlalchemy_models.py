from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class HCPInteraction(Base):
    __tablename__ = "hcp_interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(100), index=True)
    hcp_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    interaction_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    interaction_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    interaction_time: Mapped[str | None] = mapped_column(String(20), nullable=True)
    topics_discussed: Mapped[str | None] = mapped_column(Text, nullable=True)
    sentiment: Mapped[str | None] = mapped_column(String(20), nullable=True)
    outcomes: Mapped[str | None] = mapped_column(Text, nullable=True)
    follow_up_email_draft: Mapped[str | None] = mapped_column(Text, nullable=True)
    conversation_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_input_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    extracted_entities_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    confidence_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    completeness_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    attendees: Mapped[list["InteractionAttendee"]] = relationship(
        back_populates="interaction", cascade="all, delete-orphan"
    )
    materials: Mapped[list["InteractionMaterial"]] = relationship(
        back_populates="interaction", cascade="all, delete-orphan"
    )
    samples: Mapped[list["InteractionSample"]] = relationship(
        back_populates="interaction", cascade="all, delete-orphan"
    )
    followups: Mapped[list["InteractionFollowUp"]] = relationship(
        back_populates="interaction", cascade="all, delete-orphan"
    )


class InteractionAttendee(Base):
    __tablename__ = "interaction_attendees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interaction_id: Mapped[int] = mapped_column(
        ForeignKey("hcp_interactions.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))
    role: Mapped[str | None] = mapped_column(String(255), nullable=True)

    interaction: Mapped[HCPInteraction] = relationship(back_populates="attendees")


class InteractionMaterial(Base):
    __tablename__ = "interaction_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interaction_id: Mapped[int] = mapped_column(
        ForeignKey("hcp_interactions.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    material_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    product_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)

    interaction: Mapped[HCPInteraction] = relationship(back_populates="materials")


class InteractionSample(Base):
    __tablename__ = "interaction_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interaction_id: Mapped[int] = mapped_column(
        ForeignKey("hcp_interactions.id", ondelete="CASCADE"), index=True
    )
    product_name: Mapped[str] = mapped_column(String(255))
    sample_identifier: Mapped[str | None] = mapped_column(String(100), nullable=True)
    quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    interaction: Mapped[HCPInteraction] = relationship(back_populates="samples")


class InteractionFollowUp(Base):
    __tablename__ = "interaction_followups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interaction_id: Mapped[int] = mapped_column(
        ForeignKey("hcp_interactions.id", ondelete="CASCADE"), index=True
    )
    action_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    due_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    priority: Mapped[str | None] = mapped_column(String(50), nullable=True)

    interaction: Mapped[HCPInteraction] = relationship(back_populates="followups")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(100), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    tool_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
