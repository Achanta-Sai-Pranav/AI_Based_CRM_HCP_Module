from __future__ import annotations

from typing import Any

from app.schemas.interaction import (
    CompletenessMetadata,
    ConfidenceMetadata,
    InteractionPatch,
    InteractionState,
)


PATCHABLE_FIELDS = {
    "hcp_name",
    "interaction_type",
    "date",
    "time",
    "attendees",
    "topics_discussed",
    "materials_shared",
    "samples_distributed",
    "sentiment",
    "outcomes",
    "follow_up_actions",
    "follow_up_email_draft",
    "conversation_summary",
    "extracted_entities",
    "confidence",
    "completeness",
    "raw_inputs",
}


def patch_to_updates(patch: InteractionPatch) -> tuple[dict[str, Any], list[str]]:
    raw = patch.model_dump(exclude_none=True, mode="json")
    updates: dict[str, Any] = {}
    updated_fields: list[str] = []
    for key, value in raw.items():
        if key in PATCHABLE_FIELDS:
            updates[key] = value
            updated_fields.append(key)
    return updates, updated_fields


def merge_interaction_state(
    current: InteractionState, patch: InteractionPatch | dict[str, Any]
) -> tuple[InteractionState, list[str]]:
    patch_model = patch if isinstance(patch, InteractionPatch) else InteractionPatch(**patch)
    updates, updated_fields = patch_to_updates(patch_model)
    merged_payload = current.model_dump(mode="python")
    merged_payload.update(updates)
    merged = InteractionState.model_validate(merged_payload)
    return merged, updated_fields


def compute_completeness(state: InteractionState) -> CompletenessMetadata:
    required = ["hcp_name", "interaction_type", "date", "topics_discussed"]
    missing: list[str] = []
    for field_name in required:
        value = getattr(state, field_name)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field_name)
    return CompletenessMetadata(
        required_fields=required,
        missing_required_fields=missing,
        is_complete=len(missing) == 0,
    )


def normalize_confidence(value: dict[str, Any] | ConfidenceMetadata | None) -> ConfidenceMetadata:
    if value is None:
        return ConfidenceMetadata()
    if isinstance(value, ConfidenceMetadata):
        return value
    return ConfidenceMetadata(**value)
