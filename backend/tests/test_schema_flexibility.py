from __future__ import annotations

from app.schemas.interaction import InteractionPatch, InteractionState


def test_interaction_patch_accepts_list_or_string_inputs() -> None:
    patch = InteractionPatch(
        attendees='["Rep One", "Rep Two"]',
        materials_shared='[{"title":"Product X Brochure"}]',
        samples_distributed='[{"product_name":"Product X","quantity":"4","unit":"packs"}]',
        follow_up_actions='["Schedule follow-up meeting"]',
        follow_up_email_draft="Subject: Follow-up\n\nDear Dr. Smith, ...",
        raw_inputs='["Met Dr. Smith and discussed Product X"]',
    )

    assert patch.attendees == ["Rep One", "Rep Two"]
    assert patch.materials_shared is not None
    assert patch.materials_shared[0].title == "Product X Brochure"
    assert patch.samples_distributed is not None
    assert patch.samples_distributed[0].quantity == 4
    assert patch.follow_up_actions is not None
    assert patch.follow_up_actions[0].action_text == "Schedule follow-up meeting"
    assert patch.follow_up_email_draft is not None
    assert patch.raw_inputs == ["Met Dr. Smith and discussed Product X"]


def test_interaction_state_normalizes_stringified_collections() -> None:
    state = InteractionState(
        attendees='["Rep A", "Rep B"]',
        materials_shared='[{"title":"Leave-behind deck"}]',
        samples_distributed='[{"product_name":"Product X","quantity":"2"}]',
        follow_up_actions='["Send efficacy study"]',
        raw_inputs='["Initial voice note"]',
    )

    assert state.attendees == ["Rep A", "Rep B"]
    assert state.samples_distributed[0].quantity == 2
    assert state.follow_up_actions[0].action_text == "Send efficacy study"
    assert state.raw_inputs == ["Initial voice note"]
