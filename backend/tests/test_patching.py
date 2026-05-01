from app.schemas.interaction import InteractionPatch, InteractionState
from app.utils.patching import compute_completeness, merge_interaction_state


def test_merge_interaction_state_updates_only_target_fields() -> None:
    current = InteractionState(
        hcp_name="Dr. Smith",
        sentiment="positive",
        topics_discussed="Product X efficacy",
        date="2026-04-29",
    )
    patch = InteractionPatch(sentiment="negative")

    merged, updated_fields = merge_interaction_state(current, patch)

    assert merged.hcp_name == "Dr. Smith"
    assert merged.sentiment == "negative"
    assert "sentiment" in updated_fields
    assert "hcp_name" not in updated_fields


def test_compute_completeness_detects_missing_required_fields() -> None:
    state = InteractionState(hcp_name="Dr. Taylor", topics_discussed="Adherence", date="2026-04-30")

    completeness = compute_completeness(state)

    assert completeness.is_complete is False
    assert "interaction_type" in completeness.missing_required_fields
