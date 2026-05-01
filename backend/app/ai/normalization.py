from __future__ import annotations

import json
import re
from typing import Any


INTEGER_FIELDS = {"quantity"}


def _looks_like_json(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    return (
        (stripped.startswith("{") and stripped.endswith("}"))
        or (stripped.startswith("[") and stripped.endswith("]"))
        or (stripped.startswith('"') and stripped.endswith('"'))
    )


def parse_json_string(value: Any) -> Any:
    if not isinstance(value, str):
        return value

    text = value.strip()
    if not text or not _looks_like_json(text):
        return value

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return value
    return parsed


def maybe_int(value: Any) -> Any:
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"-?\d+", text):
            try:
                return int(text)
            except ValueError:
                return value
    return value


def normalize_llm_value(value: Any, depth: int = 0, max_depth: int = 6) -> Any:
    if depth > max_depth:
        return value

    if hasattr(value, "model_dump"):
        try:
            value = value.model_dump(mode="python")
        except TypeError:
            value = value.model_dump()

    parsed = parse_json_string(value)
    if parsed is not value:
        return normalize_llm_value(parsed, depth + 1, max_depth=max_depth)

    if isinstance(value, dict):
        normalized: dict[str, Any] = {}
        for key, nested in value.items():
            normalized_key = str(key)
            normalized_value = normalize_llm_value(nested, depth + 1, max_depth=max_depth)
            if normalized_key in INTEGER_FIELDS:
                normalized_value = maybe_int(normalized_value)
            normalized[normalized_key] = normalized_value
        return normalized

    if isinstance(value, list):
        return [normalize_llm_value(item, depth + 1, max_depth=max_depth) for item in value]

    return maybe_int(value)


def ensure_list(value: Any) -> list[Any] | None:
    normalized = normalize_llm_value(value)
    if normalized is None:
        return None
    if isinstance(normalized, list):
        return normalized
    if isinstance(normalized, str):
        text = normalized.strip()
        if not text:
            return []
        return [text]
    return [normalized]


def normalize_llm_payload(value: Any) -> dict[str, Any]:
    normalized = normalize_llm_value(value)
    if isinstance(normalized, dict):
        return normalized
    if isinstance(normalized, list):
        return {"items": normalized}
    if normalized is None:
        return {}
    return {"value": normalized}
