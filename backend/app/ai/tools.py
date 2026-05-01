from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.ai.normalization import ensure_list, normalize_llm_payload, normalize_llm_value
from app.ai.prompts import (
    DRAFT_EMAIL_PROMPT,
    EDIT_INTERACTION_PROMPT,
    FOLLOWUP_PROMPT,
    LOG_INTERACTION_PROMPT,
    MATERIAL_SAMPLE_PROMPT,
    SUMMARY_PROMPT,
    VALIDATION_PROMPT,
)
from app.schemas.interaction import (
    CompletenessMetadata,
    FollowUpAction,
    InteractionPatch,
    InteractionState,
    MaterialItem,
    SampleItem,
    ToolExecutionResult,
    ValidationState,
)
from app.utils.patching import patch_to_updates


VALID_INTERACTION_TYPES = {"meeting", "call", "email", "conference", "virtual", "other"}
VALID_SENTIMENTS = {"positive", "neutral", "negative"}
MATERIAL_HINTS: tuple[tuple[str, str], ...] = (
    (r"\bbrochures?\b", "Brochures"),
    (r"\bleaflets?\b", "Leaflets"),
    (r"\bdecks?\b", "Decks"),
    (r"\bslides?\b", "Slides"),
    (r"\bhandouts?\b", "Handouts"),
    (r"\bflyers?\b", "Flyers"),
)


class LooseInteractionPatch(BaseModel):
    hcp_name: str | None = None
    interaction_type: str | None = None
    date: str | None = None
    time: str | None = None
    attendees: list[str] | str | None = None
    topics_discussed: str | None = None
    materials_shared: list[dict[str, Any] | str] | str | None = None
    samples_distributed: list[dict[str, Any] | str] | str | None = None
    sentiment: str | None = None
    outcomes: str | None = None
    follow_up_actions: list[dict[str, Any] | str] | str | None = None
    follow_up_email_draft: str | None = None
    conversation_summary: str | None = None
    extracted_entities: dict[str, Any] | str | None = None


class PatchExtractionOutput(BaseModel):
    patch: LooseInteractionPatch | dict[str, Any] | str = Field(default_factory=LooseInteractionPatch)
    extracted_entities: dict[str, Any] | str = Field(default_factory=dict)
    conversation_summary: str | None = None
    confidence: float | str = Field(default=0.7)
    field_confidence: dict[str, float] | str = Field(default_factory=dict)
    reasoning_note: str = ""
    warnings: list[str] | str = Field(default_factory=list)


class FollowupOutput(BaseModel):
    follow_up_actions: list[dict[str, Any] | str] | str | None = Field(default_factory=list)
    reasoning_note: str = ""
    confidence: float | str = Field(default=0.75)
    warnings: list[str] | str = Field(default_factory=list)


class MaterialSampleOutput(BaseModel):
    materials_shared: list[dict[str, Any] | str] | str | None = None
    samples_distributed: list[dict[str, Any] | str] | str | None = None
    reasoning_note: str = ""
    confidence: float | str = Field(default=0.75)
    warnings: list[str] | str = Field(default_factory=list)


class SummaryOutput(BaseModel):
    conversation_summary: str = ""
    reasoning_note: str = ""
    confidence: float | str = Field(default=0.8)
    warnings: list[str] | str = Field(default_factory=list)


class EmailDraftOutput(BaseModel):
    follow_up_email_draft: str = ""
    reasoning_note: str = ""
    confidence: float | str = Field(default=0.8)
    warnings: list[str] | str = Field(default_factory=list)


class CompletenessOutput(BaseModel):
    missing_fields: list[str] | str = Field(default_factory=list)
    warnings: list[str] | str = Field(default_factory=list)
    is_complete: bool | str = False
    confidence: float | str = Field(default=0.8)
    reasoning_note: str = ""


def _extract_text_content(value: Any) -> str:
    content = getattr(value, "content", value)
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                text = item.strip()
                if text:
                    parts.append(text)
                continue
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text).strip())
        return " ".join([part for part in parts if part]).strip()
    return str(content).strip()


def _extract_json_object_from_text(text: str) -> Any:
    stripped = text.strip()
    if not stripped:
        return {}

    direct = normalize_llm_value(stripped)
    if isinstance(direct, (dict, list)):
        return direct

    decoder = json.JSONDecoder()
    for start, char in enumerate(stripped):
        if char not in "{[":
            continue
        try:
            parsed, _ = decoder.raw_decode(stripped[start:])
            if isinstance(parsed, (dict, list)):
                return parsed
        except ValueError:
            continue
    return {}


def _as_list_of_strings(value: Any) -> list[str]:
    entries = ensure_list(value)
    if not entries:
        return []
    parsed: list[str] = []
    for item in entries:
        text = str(item).strip()
        if text:
            parsed.append(text)
    return parsed


def _as_dict(value: Any) -> dict[str, Any]:
    normalized = normalize_llm_value(value)
    if isinstance(normalized, dict):
        return normalized
    return {}


def _as_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        try:
            return float(text)
        except ValueError:
            return default
    return default


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "1"}:
            return True
        if lowered in {"false", "no", "0"}:
            return False
    return default


def _safe_warnings(value: Any) -> list[str]:
    warnings = _as_list_of_strings(value)
    return warnings[:20]


def _normalize_field_confidence(value: Any) -> dict[str, float]:
    raw = _as_dict(value)
    normalized: dict[str, float] = {}
    for key, score in raw.items():
        score_float = _as_float(score, default=-1.0)
        if 0.0 <= score_float <= 1.0:
            normalized[str(key)] = score_float
    return normalized


def _normalize_patch_extraction_payload(payload: Any) -> dict[str, Any]:
    root = normalize_llm_payload(payload)
    if "value" in root and isinstance(root["value"], dict):
        root = normalize_llm_payload(root["value"])

    patch_value = root.get("patch", {})
    if isinstance(patch_value, list) and patch_value and isinstance(patch_value[0], dict):
        patch_value = patch_value[0]
    patch = _as_dict(patch_value)
    if not patch:
        patch_keys = {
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
        }
        patch = {key: root[key] for key in patch_keys if key in root}

    extracted_entities = _as_dict(root.get("extracted_entities", {}))
    if not extracted_entities and isinstance(patch.get("extracted_entities"), dict):
        extracted_entities = patch["extracted_entities"]

    conversation_summary = root.get("conversation_summary")
    if conversation_summary is None and isinstance(patch.get("conversation_summary"), str):
        conversation_summary = patch["conversation_summary"]
    if conversation_summary is not None:
        conversation_summary = str(conversation_summary)

    return {
        "patch": patch,
        "extracted_entities": extracted_entities,
        "conversation_summary": conversation_summary,
        "confidence": _as_float(root.get("confidence"), default=0.7),
        "field_confidence": _normalize_field_confidence(root.get("field_confidence", {})),
        "reasoning_note": str(root.get("reasoning_note", "") or ""),
        "warnings": _safe_warnings(root.get("warnings", [])),
    }


def _normalize_followup_payload(payload: Any) -> dict[str, Any]:
    root = normalize_llm_payload(payload)
    if "value" in root and isinstance(root["value"], dict):
        root = normalize_llm_payload(root["value"])

    actions = root.get("follow_up_actions")
    if actions is None and "items" in root:
        actions = root["items"]

    return {
        "follow_up_actions": ensure_list(actions) or [],
        "reasoning_note": str(root.get("reasoning_note", "") or ""),
        "confidence": _as_float(root.get("confidence"), default=0.75),
        "warnings": _safe_warnings(root.get("warnings", [])),
    }


def _normalize_material_payload(payload: Any) -> dict[str, Any]:
    root = normalize_llm_payload(payload)
    if "value" in root and isinstance(root["value"], dict):
        root = normalize_llm_payload(root["value"])

    materials = root.get("materials_shared")
    samples = root.get("samples_distributed")
    if materials is None and isinstance(root.get("items"), list):
        materials = root["items"]

    return {
        "materials_shared": materials,
        "samples_distributed": samples,
        "reasoning_note": str(root.get("reasoning_note", "") or ""),
        "confidence": _as_float(root.get("confidence"), default=0.75),
        "warnings": _safe_warnings(root.get("warnings", [])),
    }


def _normalize_summary_payload(payload: Any) -> dict[str, Any]:
    root = normalize_llm_payload(payload)
    if "value" in root and isinstance(root["value"], dict):
        root = normalize_llm_payload(root["value"])

    summary_value = root.get("conversation_summary")
    if summary_value is None and isinstance(root.get("value"), str):
        summary_value = root["value"]

    summary = str(summary_value or "").strip()
    return {
        "conversation_summary": summary,
        "reasoning_note": str(root.get("reasoning_note", "") or ""),
        "confidence": _as_float(root.get("confidence"), default=0.8),
        "warnings": _safe_warnings(root.get("warnings", [])),
    }


def _normalize_email_draft_payload(payload: Any) -> dict[str, Any]:
    root = normalize_llm_payload(payload)
    if "value" in root and isinstance(root["value"], dict):
        root = normalize_llm_payload(root["value"])

    draft_value = root.get("follow_up_email_draft")
    if draft_value is None and isinstance(root.get("value"), str):
        draft_value = root["value"]

    draft = str(draft_value or "").strip()
    return {
        "follow_up_email_draft": draft,
        "reasoning_note": str(root.get("reasoning_note", "") or ""),
        "confidence": _as_float(root.get("confidence"), default=0.8),
        "warnings": _safe_warnings(root.get("warnings", [])),
    }


def _normalize_completeness_payload(payload: Any) -> dict[str, Any]:
    root = normalize_llm_payload(payload)
    if "value" in root and isinstance(root["value"], dict):
        root = normalize_llm_payload(root["value"])

    missing = root.get("missing_fields")
    if missing is None and "items" in root:
        missing = root["items"]

    return {
        "missing_fields": _as_list_of_strings(missing),
        "warnings": _safe_warnings(root.get("warnings", [])),
        "is_complete": _as_bool(root.get("is_complete"), default=False),
        "confidence": _as_float(root.get("confidence"), default=0.8),
        "reasoning_note": str(root.get("reasoning_note", "") or ""),
    }


def _normalize_output_for_schema(schema: type[BaseModel], payload: Any) -> dict[str, Any]:
    if schema is PatchExtractionOutput:
        return _normalize_patch_extraction_payload(payload)
    if schema is FollowupOutput:
        return _normalize_followup_payload(payload)
    if schema is MaterialSampleOutput:
        return _normalize_material_payload(payload)
    if schema is SummaryOutput:
        return _normalize_summary_payload(payload)
    if schema is EmailDraftOutput:
        return _normalize_email_draft_payload(payload)
    if schema is CompletenessOutput:
        return _normalize_completeness_payload(payload)
    return normalize_llm_payload(payload)


def _safe_default_for_schema(schema: type[BaseModel]) -> BaseModel:
    if schema is PatchExtractionOutput:
        return schema(warnings=["Fell back to safe default tool payload."])
    if schema is FollowupOutput:
        return schema(follow_up_actions=[], warnings=["Fell back to safe default tool payload."])
    if schema is MaterialSampleOutput:
        return schema(warnings=["Fell back to safe default tool payload."])
    if schema is SummaryOutput:
        return schema(conversation_summary="", warnings=["Fell back to safe default tool payload."])
    if schema is EmailDraftOutput:
        return schema(follow_up_email_draft="", warnings=["Fell back to safe default tool payload."])
    if schema is CompletenessOutput:
        return schema(warnings=["Fell back to safe default tool payload."])
    return schema()


def _safe_failed_tool_result(
    *,
    tool_name: str,
    current_interaction: InteractionState,
    user_message: str,
    error: Exception,
) -> ToolExecutionResult:
    patch = _append_raw_input_patch(
        InteractionPatch(),
        current_interaction=current_interaction,
        user_message=user_message,
    )
    _, updated_fields = patch_to_updates(patch)
    return ToolExecutionResult(
        tool_name=tool_name,
        patch=patch,
        updated_fields=updated_fields,
        reasoning_note="Recovered from malformed LLM output using safe defaults.",
        confidence=0.0,
        warnings=[f"LLM output normalization fallback used: {error}"],
    )


def _extract_hcp_name(user_message: str) -> str | None:
    match = re.search(r"\bdr\.?\s+([A-Za-z][A-Za-z' -]{0,60})", user_message, flags=re.IGNORECASE)
    if not match:
        return None
    candidate = match.group(1).strip()
    candidate = re.split(r"[,.!?;]", candidate)[0].strip()
    candidate = re.sub(r"\s+", " ", candidate)
    if not candidate:
        return None

    parts = [part for part in candidate.split(" ") if part]
    if not parts:
        return None
    trailing_noise = {"today", "yesterday", "tomorrow", "tonight", "this", "that"}
    while parts and parts[-1].lower() in trailing_noise:
        parts.pop()
    if not parts:
        return None
    normalized_parts = [part[:1].upper() + part[1:] for part in parts]
    return f"Dr. {' '.join(normalized_parts)}"


def _infer_interaction_type(user_message: str) -> str | None:
    lowered = user_message.lower()
    if any(token in lowered for token in ("phone call", "called", "telecall", "on call")):
        return "call"
    if any(token in lowered for token in ("email", "e-mail", "mail thread")):
        return "email"
    if any(token in lowered for token in ("conference", "congress", "symposium")):
        return "conference"
    if any(token in lowered for token in ("virtual", "zoom", "teams", "video call", "webinar")):
        return "virtual"
    if any(token in lowered for token in ("met ", "meeting", "discussed with", "in-person", "in person")):
        return "meeting"
    return None


def _infer_sentiment(user_message: str) -> str | None:
    lowered = user_message.lower()
    if any(token in lowered for token in ("positive", "favorable", "favourable", "went well")):
        return "positive"
    if any(token in lowered for token in ("negative", "unfavorable", "unfavourable", "went badly", "not interested")):
        return "negative"
    if any(token in lowered for token in ("neutral", "mixed", "uncertain")):
        return "neutral"
    return None


def _infer_topic(user_message: str) -> str | None:
    patterns = (
        r"\bdiscuss(?:ed|ing)?\s+(?:about\s+)?(.+?)(?:[.!?]|$)",
        r"\btopic(?:s)?\s*(?:was|were|:)?\s*(.+?)(?:[.!?]|$)",
    )
    for pattern in patterns:
        match = re.search(pattern, user_message, flags=re.IGNORECASE)
        if not match:
            continue
        topic = re.sub(r"\s+", " ", match.group(1)).strip(" ,:;.-")
        if not topic:
            continue
        topic = topic[:1].upper() + topic[1:]
        if not topic.endswith("."):
            topic += "."
        return topic
    return None


def _infer_materials(user_message: str) -> list[MaterialItem] | None:
    lowered = user_message.lower()
    titles: list[str] = []
    for pattern, label in MATERIAL_HINTS:
        if re.search(pattern, lowered):
            titles.append(label)
    if not titles:
        return None
    unique = list(dict.fromkeys(titles))
    return [MaterialItem(title=title) for title in unique]


def _infer_date_hint(user_message: str) -> str:
    lowered = user_message.lower()
    if "yesterday" in lowered:
        return "yesterday"
    if "tomorrow" in lowered:
        return "tomorrow"
    if "today" in lowered:
        return "today"
    date_match = re.search(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", user_message)
    if date_match:
        return date_match.group(1)
    return datetime.utcnow().date().isoformat()


def _infer_time_hint(user_message: str) -> str | None:
    time_match = re.search(r"\b(\d{1,2}:\d{2}\s?(?:[AaPp][Mm])?)\b", user_message)
    if not time_match:
        return None
    return time_match.group(1)


def _supplement_log_patch(
    base_patch: InteractionPatch,
    current_interaction: InteractionState,
    user_message: str,
) -> InteractionPatch:
    patch_data = base_patch.model_dump(exclude_none=True, mode="json")

    if "hcp_name" not in patch_data and not current_interaction.hcp_name:
        inferred_hcp = _extract_hcp_name(user_message)
        if inferred_hcp:
            patch_data["hcp_name"] = inferred_hcp

    if "interaction_type" not in patch_data and current_interaction.interaction_type is None:
        inferred_type = _infer_interaction_type(user_message)
        if inferred_type:
            patch_data["interaction_type"] = inferred_type

    if "sentiment" not in patch_data and current_interaction.sentiment is None:
        inferred_sentiment = _infer_sentiment(user_message)
        if inferred_sentiment:
            patch_data["sentiment"] = inferred_sentiment

    if "topics_discussed" not in patch_data and not current_interaction.topics_discussed:
        inferred_topic = _infer_topic(user_message)
        if inferred_topic:
            patch_data["topics_discussed"] = inferred_topic

    if "materials_shared" not in patch_data and not current_interaction.materials_shared:
        inferred_materials = _infer_materials(user_message)
        if inferred_materials:
            patch_data["materials_shared"] = [item.model_dump(mode="json") for item in inferred_materials]

    if "date" not in patch_data and not current_interaction.date:
        patch_data["date"] = _infer_date_hint(user_message)

    if "time" not in patch_data and not current_interaction.time:
        inferred_time = _infer_time_hint(user_message)
        if inferred_time:
            patch_data["time"] = inferred_time

    if "conversation_summary" not in patch_data:
        summary = re.sub(r"\s+", " ", user_message).strip()
        if summary:
            patch_data["conversation_summary"] = summary

    return InteractionPatch(**patch_data)


def _invoke_structured(
    llm: Any,
    schema: type[BaseModel],
    system_prompt: str,
    user_prompt: str,
) -> BaseModel:
    messages = [
        ("system", system_prompt),
        ("human", user_prompt),
    ]

    # Preferred path: strict schema from the model runtime.
    try:
        structured_model = llm.with_structured_output(schema)
        raw = structured_model.invoke(messages)
        normalized = _normalize_output_for_schema(schema, raw)
        return schema.model_validate(normalized)
    except Exception:
        pass

    # Fallback path: looser dict payload from tool calling.
    try:
        loose_model = llm.with_structured_output(dict)
        raw = loose_model.invoke(messages)
        normalized = _normalize_output_for_schema(schema, raw)
        return schema.model_validate(normalized)
    except Exception:
        pass

    # Last fallback: parse JSON-like content from plain model text output.
    try:
        response = llm.invoke(messages)
        text = _extract_text_content(response)
        raw = _extract_json_object_from_text(text)
        normalized = _normalize_output_for_schema(schema, raw)
        return schema.model_validate(normalized)
    except Exception:
        return _safe_default_for_schema(schema)


def _build_context_blob(current_interaction: InteractionState, user_message: str) -> str:
    return json.dumps(
        {
            "current_interaction": current_interaction.model_dump(mode="json"),
            "user_message": user_message,
        },
        indent=2,
    )


def _append_raw_input_patch(
    output_patch: InteractionPatch,
    current_interaction: InteractionState,
    user_message: str,
) -> InteractionPatch:
    raw_inputs = list(current_interaction.raw_inputs)
    raw_inputs.append(user_message)
    raw_inputs = raw_inputs[-50:]
    patch_dict = output_patch.model_dump(exclude_none=True, mode="json")
    patch_dict["raw_inputs"] = raw_inputs
    return InteractionPatch(**patch_dict)


def _coerce_attendees(value: Any) -> list[str] | None:
    entries = ensure_list(value)
    if entries is None:
        return None
    parsed: list[str] = []
    for item in entries:
        if isinstance(item, str) and "," in item:
            parsed.extend([part.strip() for part in item.split(",") if part.strip()])
            continue
        text = str(item).strip()
        if text:
            parsed.append(text)
    return parsed


def _coerce_materials(value: Any) -> list[MaterialItem] | None:
    normalized = normalize_llm_value(value)
    if normalized is None:
        return None
    if isinstance(normalized, str):
        text = normalized.strip()
        return [MaterialItem(title=text)] if text else []
    if isinstance(normalized, dict):
        normalized = [normalized]
    if isinstance(normalized, list):
        parsed: list[MaterialItem] = []
        for item in normalized:
            if isinstance(item, MaterialItem):
                parsed.append(item)
                continue
            if isinstance(item, str):
                text = item.strip()
                if text:
                    parsed.append(MaterialItem(title=text))
                continue
            if isinstance(item, dict):
                payload = dict(item)
                if not payload.get("title"):
                    payload["title"] = (
                        payload.get("name")
                        or payload.get("material")
                        or payload.get("product_ref")
                        or "Material"
                    )
                parsed.append(MaterialItem(**payload))
        return parsed
    return None


def _coerce_samples(value: Any) -> list[SampleItem] | None:
    normalized = normalize_llm_value(value)
    if normalized is None:
        return None
    if isinstance(normalized, str):
        text = normalized.strip()
        return [SampleItem(product_name=text)] if text else []
    if isinstance(normalized, dict):
        normalized = [normalized]
    if isinstance(normalized, list):
        parsed: list[SampleItem] = []
        for item in normalized:
            if isinstance(item, SampleItem):
                parsed.append(item)
                continue
            if isinstance(item, str):
                text = item.strip()
                if text:
                    parsed.append(SampleItem(product_name=text))
                continue
            if isinstance(item, dict):
                payload = dict(item)
                if not payload.get("product_name"):
                    payload["product_name"] = (
                        payload.get("title")
                        or payload.get("name")
                        or payload.get("sample_identifier")
                        or "Sample"
                    )
                quantity = payload.get("quantity")
                if isinstance(quantity, str) and quantity.strip().lstrip("-").isdigit():
                    payload["quantity"] = int(quantity.strip())
                parsed.append(SampleItem(**payload))
        return parsed
    return None


def _coerce_followups(value: Any) -> list[FollowUpAction] | None:
    normalized = normalize_llm_value(value)
    if normalized is None:
        return None
    if isinstance(normalized, str):
        entries = [item.strip() for item in normalized.replace(";", "\n").split("\n") if item.strip()]
        return [FollowUpAction(action_text=entry, status="pending") for entry in entries]
    if isinstance(normalized, dict):
        normalized = [normalized]
    if isinstance(normalized, list):
        parsed: list[FollowUpAction] = []
        for item in normalized:
            if isinstance(item, FollowUpAction):
                parsed.append(item)
                continue
            if isinstance(item, str):
                text = item.strip()
                if text:
                    parsed.append(FollowUpAction(action_text=text, status="pending"))
                continue
            if isinstance(item, dict):
                payload = dict(item)
                if not payload.get("action_text"):
                    payload["action_text"] = payload.get("action") or payload.get("text") or "Follow up"
                if not payload.get("status"):
                    payload["status"] = "pending"
                parsed.append(FollowUpAction(**payload))
        return parsed
    return None


def _normalize_interaction_type(value: str | None) -> str | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    if not lowered:
        return None
    if lowered in VALID_INTERACTION_TYPES:
        return lowered

    mapping = {
        "discussion": "meeting",
        "in-person": "meeting",
        "in person": "meeting",
        "visit": "meeting",
        "appointment": "meeting",
        "phone": "call",
        "phone call": "call",
        "telecall": "call",
        "call": "call",
        "email": "email",
        "e-mail": "email",
        "mail": "email",
        "conference": "conference",
        "congress": "conference",
        "symposium": "conference",
        "webinar": "virtual",
        "virtual meeting": "virtual",
        "zoom": "virtual",
        "teams": "virtual",
        "video call": "virtual",
        "online": "virtual",
    }
    if lowered in mapping:
        return mapping[lowered]

    if "conference" in lowered or "congress" in lowered or "symposium" in lowered:
        return "conference"
    if "email" in lowered or "mail" in lowered:
        return "email"
    if "virtual" in lowered or "video" in lowered or "zoom" in lowered or "teams" in lowered:
        return "virtual"
    if "call" in lowered or "phone" in lowered:
        return "call"
    if "meeting" in lowered or "discussion" in lowered or "visit" in lowered:
        return "meeting"

    return "other"


def _normalize_sentiment(value: str | None) -> str | None:
    if value is None:
        return None
    lowered = value.strip().lower()
    if not lowered:
        return None
    if lowered in VALID_SENTIMENTS:
        return lowered

    if lowered in {"pos", "favorable", "favourable", "good"}:
        return "positive"
    if lowered in {"neg", "unfavorable", "unfavourable", "bad"}:
        return "negative"
    if lowered in {"mixed", "uncertain"}:
        return "neutral"

    return None


def _coerce_patch(loose: LooseInteractionPatch | dict[str, Any] | str | None) -> InteractionPatch:
    normalized_input = normalize_llm_value(loose)
    if isinstance(normalized_input, LooseInteractionPatch):
        normalized_loose = normalized_input
    elif isinstance(normalized_input, dict):
        normalized_loose = LooseInteractionPatch.model_validate(normalized_input)
    elif normalized_input is None:
        normalized_loose = LooseInteractionPatch()
    else:
        normalized_loose = LooseInteractionPatch()

    patch: dict[str, Any] = {}
    if normalized_loose.hcp_name is not None:
        patch["hcp_name"] = normalized_loose.hcp_name
    if normalized_loose.interaction_type is not None:
        normalized_interaction_type = _normalize_interaction_type(normalized_loose.interaction_type)
        if normalized_interaction_type is not None:
            patch["interaction_type"] = normalized_interaction_type
    if normalized_loose.date is not None:
        patch["date"] = normalized_loose.date
    if normalized_loose.time is not None:
        patch["time"] = normalized_loose.time
    attendees = _coerce_attendees(normalized_loose.attendees)
    if attendees is not None:
        patch["attendees"] = attendees
    if normalized_loose.topics_discussed is not None:
        patch["topics_discussed"] = normalized_loose.topics_discussed
    materials = _coerce_materials(normalized_loose.materials_shared)
    if materials is not None:
        patch["materials_shared"] = materials
    samples = _coerce_samples(normalized_loose.samples_distributed)
    if samples is not None:
        patch["samples_distributed"] = samples
    if normalized_loose.sentiment is not None:
        normalized_sentiment = _normalize_sentiment(normalized_loose.sentiment)
        if normalized_sentiment is not None:
            patch["sentiment"] = normalized_sentiment
    if normalized_loose.outcomes is not None:
        patch["outcomes"] = normalized_loose.outcomes
    followups = _coerce_followups(normalized_loose.follow_up_actions)
    if followups is not None:
        patch["follow_up_actions"] = followups
    if normalized_loose.follow_up_email_draft is not None:
        patch["follow_up_email_draft"] = normalized_loose.follow_up_email_draft
    if normalized_loose.conversation_summary is not None:
        patch["conversation_summary"] = normalized_loose.conversation_summary
    if normalized_loose.extracted_entities is not None:
        patch["extracted_entities"] = _as_dict(normalized_loose.extracted_entities)
    return InteractionPatch(**patch)


def log_interaction(
    user_message: str,
    current_interaction: InteractionState,
    llm: Any,
) -> ToolExecutionResult:
    try:
        context = _build_context_blob(current_interaction, user_message)
        extracted = _invoke_structured(llm, PatchExtractionOutput, LOG_INTERACTION_PROMPT, context)

        base_patch = _supplement_log_patch(
            _coerce_patch(extracted.patch),
            current_interaction=current_interaction,
            user_message=user_message,
        )
        patch_dict = base_patch.model_dump(exclude_none=True, mode="json")
        entities = _as_dict(extracted.extracted_entities)
        if entities:
            patch_dict["extracted_entities"] = entities
        if extracted.conversation_summary and "conversation_summary" not in patch_dict:
            patch_dict["conversation_summary"] = extracted.conversation_summary
        patch_dict["confidence"] = {
            "overall": _as_float(extracted.confidence, default=0.7),
            "field_scores": _normalize_field_confidence(extracted.field_confidence),
        }
        patch = _append_raw_input_patch(
            InteractionPatch(**patch_dict), current_interaction=current_interaction, user_message=user_message
        )
        _, updated_fields = patch_to_updates(patch)
        warnings = _safe_warnings(extracted.warnings)
        return ToolExecutionResult(
            tool_name="Log Interaction",
            patch=patch,
            updated_fields=updated_fields,
            reasoning_note=extracted.reasoning_note,
            confidence=_as_float(extracted.confidence, default=0.7),
            warnings=warnings,
        )
    except Exception as exc:
        return _safe_failed_tool_result(
            tool_name="Log Interaction",
            current_interaction=current_interaction,
            user_message=user_message,
            error=exc,
        )


def edit_interaction(
    user_message: str,
    current_interaction: InteractionState,
    llm: Any,
) -> ToolExecutionResult:
    try:
        context = _build_context_blob(current_interaction, user_message)
        extracted = _invoke_structured(llm, PatchExtractionOutput, EDIT_INTERACTION_PROMPT, context)

        patch = _append_raw_input_patch(
            _coerce_patch(extracted.patch), current_interaction=current_interaction, user_message=user_message
        )
        _, updated_fields = patch_to_updates(patch)
        return ToolExecutionResult(
            tool_name="Edit Interaction",
            patch=patch,
            updated_fields=updated_fields,
            reasoning_note=extracted.reasoning_note,
            confidence=_as_float(extracted.confidence, default=0.7),
            warnings=_safe_warnings(extracted.warnings),
        )
    except Exception as exc:
        return _safe_failed_tool_result(
            tool_name="Edit Interaction",
            current_interaction=current_interaction,
            user_message=user_message,
            error=exc,
        )


def suggest_followup_actions(
    user_message: str,
    current_interaction: InteractionState,
    llm: Any,
) -> ToolExecutionResult:
    try:
        context = _build_context_blob(current_interaction, user_message)
        output = _invoke_structured(llm, FollowupOutput, FOLLOWUP_PROMPT, context)
        patch = InteractionPatch(follow_up_actions=_coerce_followups(output.follow_up_actions))
        _, updated_fields = patch_to_updates(patch)
        return ToolExecutionResult(
            tool_name="Suggest Follow-up Actions",
            patch=patch,
            updated_fields=updated_fields,
            reasoning_note=output.reasoning_note,
            confidence=_as_float(output.confidence, default=0.75),
            warnings=_safe_warnings(output.warnings),
        )
    except Exception as exc:
        return _safe_failed_tool_result(
            tool_name="Suggest Follow-up Actions",
            current_interaction=current_interaction,
            user_message=user_message,
            error=exc,
        )


def manage_materials_samples(
    user_message: str,
    current_interaction: InteractionState,
    llm: Any,
) -> ToolExecutionResult:
    try:
        context = _build_context_blob(current_interaction, user_message)
        output = _invoke_structured(llm, MaterialSampleOutput, MATERIAL_SAMPLE_PROMPT, context)
        patch = InteractionPatch(
            materials_shared=_coerce_materials(output.materials_shared),
            samples_distributed=_coerce_samples(output.samples_distributed),
        )
        _, updated_fields = patch_to_updates(patch)
        return ToolExecutionResult(
            tool_name="Manage Materials / Samples",
            patch=patch,
            updated_fields=updated_fields,
            reasoning_note=output.reasoning_note,
            confidence=_as_float(output.confidence, default=0.75),
            warnings=_safe_warnings(output.warnings),
        )
    except Exception as exc:
        return _safe_failed_tool_result(
            tool_name="Manage Materials / Samples",
            current_interaction=current_interaction,
            user_message=user_message,
            error=exc,
        )


def summarize_interaction(
    user_message: str,
    current_interaction: InteractionState,
    llm: Any,
) -> ToolExecutionResult:
    try:
        context = _build_context_blob(current_interaction, user_message)
        output = _invoke_structured(llm, SummaryOutput, SUMMARY_PROMPT, context)
        patch = InteractionPatch(conversation_summary=output.conversation_summary)
        _, updated_fields = patch_to_updates(patch)
        return ToolExecutionResult(
            tool_name="Summarize Interaction",
            patch=patch,
            updated_fields=updated_fields,
            reasoning_note=output.reasoning_note,
            confidence=_as_float(output.confidence, default=0.8),
            warnings=_safe_warnings(output.warnings),
        )
    except Exception as exc:
        return _safe_failed_tool_result(
            tool_name="Summarize Interaction",
            current_interaction=current_interaction,
            user_message=user_message,
            error=exc,
        )


def draft_followup_email(
    user_message: str,
    current_interaction: InteractionState,
    llm: Any,
) -> ToolExecutionResult:
    try:
        context = _build_context_blob(current_interaction, user_message)
        output = _invoke_structured(llm, EmailDraftOutput, DRAFT_EMAIL_PROMPT, context)
        patch = InteractionPatch(follow_up_email_draft=output.follow_up_email_draft)
        _, updated_fields = patch_to_updates(patch)
        return ToolExecutionResult(
            tool_name="Draft Follow-up Email",
            patch=patch,
            updated_fields=updated_fields,
            reasoning_note=output.reasoning_note,
            confidence=_as_float(output.confidence, default=0.8),
            warnings=_safe_warnings(output.warnings),
        )
    except Exception as exc:
        return _safe_failed_tool_result(
            tool_name="Draft Follow-up Email",
            current_interaction=current_interaction,
            user_message=user_message,
            error=exc,
        )


def validate_interaction_completeness(
    user_message: str,
    current_interaction: InteractionState,
    llm: Any,
) -> tuple[ToolExecutionResult, ValidationState]:
    try:
        context = _build_context_blob(current_interaction, user_message)
        output = _invoke_structured(llm, CompletenessOutput, VALIDATION_PROMPT, context)
        missing_fields = _as_list_of_strings(output.missing_fields)
        warnings = _safe_warnings(output.warnings)
        is_complete = _as_bool(output.is_complete, default=False)

        completeness = CompletenessMetadata(
            required_fields=["hcp_name", "interaction_type", "date", "topics_discussed"],
            missing_required_fields=missing_fields,
            is_complete=is_complete,
        )
        patch = InteractionPatch(completeness=completeness)
        _, updated_fields = patch_to_updates(patch)
        result = ToolExecutionResult(
            tool_name="Validate Interaction Completeness",
            patch=patch,
            updated_fields=updated_fields,
            reasoning_note=output.reasoning_note,
            confidence=_as_float(output.confidence, default=0.8),
            warnings=warnings,
        )
        validation = ValidationState(
            missing_fields=missing_fields,
            warnings=warnings,
            is_complete=is_complete,
        )
        return result, validation
    except Exception as exc:
        fallback = _safe_failed_tool_result(
            tool_name="Validate Interaction Completeness",
            current_interaction=current_interaction,
            user_message=user_message,
            error=exc,
        )
        validation = ValidationState(missing_fields=[], warnings=fallback.warnings, is_complete=False)
        return fallback, validation
