from __future__ import annotations

import json
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Sentiment(str, Enum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"


class InteractionType(str, Enum):
    meeting = "meeting"
    call = "call"
    email = "email"
    conference = "conference"
    virtual = "virtual"
    other = "other"


class MaterialItem(BaseModel):
    title: str = Field(..., description="Material title, brochure name, or deck name")
    material_type: str | None = Field(default=None, description="brochure/pdf/deck/leaflet")
    product_ref: str | None = Field(default=None, description="Associated product name")
    details: str | None = Field(default=None, description="Any extra detail")


class SampleItem(BaseModel):
    product_name: str
    sample_identifier: str | None = None
    quantity: int | None = None
    unit: str | None = None
    notes: str | None = None


class FollowUpAction(BaseModel):
    action_text: str
    status: str = "pending"
    due_date: str | None = None
    priority: str | None = None


class ConfidenceMetadata(BaseModel):
    overall: float = Field(default=0.0, ge=0.0, le=1.0)
    field_scores: dict[str, float] = Field(default_factory=dict)

    @field_validator("field_scores")
    @classmethod
    def validate_scores(cls, value: dict[str, float]) -> dict[str, float]:
        for field_name, score in value.items():
            if not 0.0 <= score <= 1.0:
                raise ValueError(f"field confidence for {field_name} must be between 0 and 1")
        return value


class CompletenessMetadata(BaseModel):
    required_fields: list[str] = Field(
        default_factory=lambda: ["hcp_name", "interaction_type", "date", "topics_discussed"]
    )
    missing_required_fields: list[str] = Field(default_factory=list)
    is_complete: bool = False


class InteractionState(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: int | None = None
    hcp_name: str | None = None
    interaction_type: InteractionType | None = None
    date: str | None = None
    time: str | None = None
    attendees: list[str] = Field(default_factory=list)
    topics_discussed: str | None = None
    materials_shared: list[MaterialItem] = Field(default_factory=list)
    samples_distributed: list[SampleItem] = Field(default_factory=list)
    sentiment: Sentiment | None = None
    outcomes: str | None = None
    follow_up_actions: list[FollowUpAction] = Field(default_factory=list)
    follow_up_email_draft: str | None = None
    conversation_summary: str | None = None
    extracted_entities: dict[str, Any] = Field(default_factory=dict)
    confidence: ConfidenceMetadata = Field(default_factory=ConfidenceMetadata)
    completeness: CompletenessMetadata = Field(default_factory=CompletenessMetadata)
    raw_inputs: list[str] = Field(default_factory=list)

    @staticmethod
    def _parse_json_string(value: Any) -> Any:
        if not isinstance(value, str):
            return value
        text = value.strip()
        if not text:
            return value
        if not (
            (text.startswith("[") and text.endswith("]"))
            or (text.startswith("{") and text.endswith("}"))
            or (text.startswith('"') and text.endswith('"'))
        ):
            return value
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return value

    @classmethod
    def _as_list(cls, value: Any, *, split_csv: bool = False) -> list[Any]:
        parsed = cls._parse_json_string(value)
        if parsed is None:
            return []
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, str):
            text = parsed.strip()
            if not text:
                return []
            if split_csv:
                return [item.strip() for item in text.split(",") if item.strip()]
            return [text]
        return [parsed]

    @field_validator("attendees", mode="before")
    @classmethod
    def normalize_attendees(cls, value: Any) -> list[str]:
        entries = cls._as_list(value, split_csv=True)
        return [str(item).strip() for item in entries if str(item).strip()]

    @field_validator("materials_shared", mode="before")
    @classmethod
    def normalize_materials(cls, value: Any) -> list[Any]:
        entries = cls._as_list(value)
        normalized: list[Any] = []
        for item in entries:
            if isinstance(item, str):
                text = item.strip()
                if text:
                    normalized.append({"title": text})
                continue
            normalized.append(item)
        return normalized

    @field_validator("samples_distributed", mode="before")
    @classmethod
    def normalize_samples(cls, value: Any) -> list[Any]:
        entries = cls._as_list(value)
        normalized: list[Any] = []
        for item in entries:
            if isinstance(item, str):
                text = item.strip()
                if text:
                    normalized.append({"product_name": text})
                continue
            if isinstance(item, dict):
                quantity = item.get("quantity")
                if isinstance(quantity, str) and quantity.strip().lstrip("-").isdigit():
                    payload = dict(item)
                    payload["quantity"] = int(quantity.strip())
                    normalized.append(payload)
                    continue
            normalized.append(item)
        return normalized

    @field_validator("follow_up_actions", mode="before")
    @classmethod
    def normalize_followups(cls, value: Any) -> list[Any]:
        entries = cls._as_list(value)
        normalized: list[Any] = []
        for item in entries:
            if isinstance(item, str):
                text = item.strip()
                if text:
                    normalized.append({"action_text": text, "status": "pending"})
                continue
            normalized.append(item)
        return normalized

    @field_validator("raw_inputs", mode="before")
    @classmethod
    def normalize_raw_inputs(cls, value: Any) -> list[str]:
        entries = cls._as_list(value)
        return [str(item).strip() for item in entries if str(item).strip()]


class InteractionPatch(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    hcp_name: str | None = None
    interaction_type: InteractionType | None = None
    date: str | None = None
    time: str | None = None
    attendees: list[str] | str | None = None
    topics_discussed: str | None = None
    materials_shared: list[MaterialItem] | str | None = None
    samples_distributed: list[SampleItem] | str | None = None
    sentiment: Sentiment | None = None
    outcomes: str | None = None
    follow_up_actions: list[FollowUpAction] | str | None = None
    follow_up_email_draft: str | None = None
    conversation_summary: str | None = None
    extracted_entities: dict[str, Any] | None = None
    confidence: ConfidenceMetadata | None = None
    completeness: CompletenessMetadata | None = None
    raw_inputs: list[str] | str | None = None

    @field_validator("attendees", mode="before")
    @classmethod
    def normalize_patch_attendees(cls, value: Any) -> Any:
        if value is None:
            return None
        return InteractionState.normalize_attendees(value)

    @field_validator("materials_shared", mode="before")
    @classmethod
    def normalize_patch_materials(cls, value: Any) -> Any:
        if value is None:
            return None
        return InteractionState.normalize_materials(value)

    @field_validator("samples_distributed", mode="before")
    @classmethod
    def normalize_patch_samples(cls, value: Any) -> Any:
        if value is None:
            return None
        return InteractionState.normalize_samples(value)

    @field_validator("follow_up_actions", mode="before")
    @classmethod
    def normalize_patch_followups(cls, value: Any) -> Any:
        if value is None:
            return None
        return InteractionState.normalize_followups(value)

    @field_validator("raw_inputs", mode="before")
    @classmethod
    def normalize_patch_raw_inputs(cls, value: Any) -> Any:
        if value is None:
            return None
        return InteractionState.normalize_raw_inputs(value)


class ToolExecutionResult(BaseModel):
    tool_name: str
    patch: InteractionPatch = Field(default_factory=InteractionPatch)
    updated_fields: list[str] = Field(default_factory=list)
    reasoning_note: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)


class ValidationState(BaseModel):
    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    is_complete: bool = False
