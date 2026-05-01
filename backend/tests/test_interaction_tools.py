from __future__ import annotations

import json
from typing import Any

from app.ai.tools import (
    draft_followup_email,
    edit_interaction,
    log_interaction,
    manage_materials_samples,
)
from app.schemas.interaction import InteractionState


class _FakeStructuredModel:
    def __init__(self, output: Any) -> None:
        self._output = output

    def invoke(self, _messages: Any) -> Any:
        return self._output


class _FakeLLM:
    def __init__(self, output_data: dict[str, Any]) -> None:
        self._output_data = output_data

    def with_structured_output(self, schema: Any) -> _FakeStructuredModel:
        output = schema(**self._output_data)
        return _FakeStructuredModel(output)


class _FailingStructuredModel:
    def invoke(self, _messages: Any) -> Any:
        raise RuntimeError("structured output failed")


class _FailingLLM:
    def with_structured_output(self, _schema: Any) -> _FailingStructuredModel:
        return _FailingStructuredModel()

    def invoke(self, _messages: Any) -> Any:
        raise RuntimeError("raw invoke failed")


def test_edit_interaction_returns_minimal_patch() -> None:
    current = InteractionState(hcp_name="Dr. Smith", sentiment="positive")
    llm = _FakeLLM(
        {
            "patch": {"hcp_name": "Dr. John", "sentiment": "negative"},
            "confidence": 0.93,
            "reasoning_note": "Applied explicit correction.",
            "warnings": [],
        }
    )

    result = edit_interaction("Actually name is Dr. John and sentiment is negative", current, llm)

    assert result.tool_name == "Edit Interaction"
    assert result.patch.hcp_name == "Dr. John"
    assert result.patch.sentiment == "negative"
    assert "raw_inputs" in result.updated_fields


def test_manage_materials_samples_updates_both_lists() -> None:
    current = InteractionState()
    llm = _FakeLLM(
        {
            "materials_shared": [
                {"title": "Product X Brochure", "material_type": "brochure", "product_ref": "Product X"}
            ],
            "samples_distributed": [
                {"product_name": "Product X", "sample_identifier": "PX-01", "quantity": 3, "unit": "packs"}
            ],
            "confidence": 0.88,
            "reasoning_note": "Added mentioned materials and samples.",
            "warnings": [],
        }
    )

    result = manage_materials_samples("Shared Product X brochure and gave 3 packs sample PX-01.", current, llm)

    assert result.patch.materials_shared is not None
    assert result.patch.samples_distributed is not None
    assert len(result.patch.materials_shared) == 1
    assert len(result.patch.samples_distributed) == 1


def test_log_interaction_coerces_string_material_to_list() -> None:
    current = InteractionState()
    llm = _FakeLLM(
        {
            "patch": {
                "hcp_name": "Dr. Smith",
                "interaction_type": "meeting",
                "date": "today",
                "topics_discussed": "Product X efficacy",
                "materials_shared": "brochure",
            },
            "confidence": 0.8,
            "field_confidence": {"materials_shared": 0.8},
            "reasoning_note": "Extracted from user note.",
            "warnings": [],
        }
    )

    result = log_interaction(
        "Met Dr. Smith, discussed Product X efficacy, shared brochure.",
        current,
        llm,
    )

    assert result.patch.materials_shared is not None
    assert result.patch.materials_shared[0].title == "brochure"


def test_log_interaction_normalizes_interaction_type_and_sentiment() -> None:
    current = InteractionState()
    llm = _FakeLLM(
        {
            "patch": {
                "hcp_name": "Dr. Stone",
                "interaction_type": "Discussion",
                "sentiment": "Positive",
            },
            "confidence": 0.86,
            "field_confidence": {"interaction_type": 0.75, "sentiment": 0.84},
            "reasoning_note": "Parsed core fields from note.",
            "warnings": [],
        }
    )

    result = log_interaction("Had a discussion with Dr. Stone. Sentiment positive.", current, llm)

    assert result.patch.interaction_type == "meeting"
    assert result.patch.sentiment == "positive"


def test_log_interaction_parses_double_encoded_patch_values() -> None:
    current = InteractionState()
    patch_payload = json.dumps(
        {
            "hcp_name": "Dr. Ada",
            "attendees": json.dumps(["Rep One", "Rep Two"]),
            "materials_shared": json.dumps([{"title": "Product X Brochure"}]),
            "samples_distributed": json.dumps(
                [{"product_name": "Product X", "quantity": "2", "unit": "packs"}]
            ),
            "sentiment": "positive",
        }
    )
    llm = _FakeLLM(
        {
            "patch": patch_payload,
            "confidence": "0.84",
            "field_confidence": json.dumps({"samples_distributed": "0.8"}),
            "reasoning_note": "Normalized from encoded JSON strings.",
            "warnings": "[]",
        }
    )

    result = log_interaction("Shared brochure and 2 sample packs for Product X.", current, llm)

    assert result.patch.hcp_name == "Dr. Ada"
    assert result.patch.attendees == ["Rep One", "Rep Two"]
    assert result.patch.materials_shared is not None
    assert result.patch.samples_distributed is not None
    assert result.patch.samples_distributed[0].quantity == 2


def test_manage_materials_samples_converts_numeric_strings_to_ints() -> None:
    current = InteractionState()
    llm = _FakeLLM(
        {
            "materials_shared": '[{"title":"Product X Brochure"}]',
            "samples_distributed": '[{"product_name":"Product X","sample_identifier":"PX-01","quantity":"3","unit":"packs"}]',
            "confidence": "0.88",
            "reasoning_note": "Converted numeric string quantity.",
            "warnings": "[]",
        }
    )

    result = manage_materials_samples("Shared brochure and 3 packs sample PX-01.", current, llm)

    assert result.patch.samples_distributed is not None
    assert result.patch.samples_distributed[0].quantity == 3


def test_log_interaction_never_crashes_when_llm_output_is_unusable() -> None:
    current = InteractionState()
    result = log_interaction("Met Dr. Smith today.", current, _FailingLLM())

    assert result.tool_name == "Log Interaction"
    assert "raw_inputs" in result.updated_fields
    assert result.warnings


def test_draft_followup_email_generates_patch_field() -> None:
    current = InteractionState(hcp_name="Dr. Smith", topics_discussed="Product X efficacy")
    llm = _FakeLLM(
        {
            "follow_up_email_draft": "Subject: Follow-up on Product X discussion\n\nDear Dr. Smith,\nThank you...",
            "confidence": 0.87,
            "reasoning_note": "Generated from interaction context.",
            "warnings": [],
        }
    )

    result = draft_followup_email("Draft a follow-up email for Dr. Smith.", current, llm)

    assert result.tool_name == "Draft Follow-up Email"
    assert result.patch.follow_up_email_draft is not None
    assert "Dr. Smith" in result.patch.follow_up_email_draft
