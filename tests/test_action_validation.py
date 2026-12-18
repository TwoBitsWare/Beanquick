"""Original-row actions are invalid without their keys, and an append cannot target an account."""

import pytest

from beanquick.importers.rules.rule_components import Action, ActionType


def test_original_row_actions_require_keys_and_reject_account_append():
    with pytest.raises(ValueError):
        Action(ActionType.SET_FROM_ORIGINAL_ROW, {})
    with pytest.raises(ValueError):
        Action(ActionType.SET_FROM_ORIGINAL_ROW, {"source_key": "金额"})
    with pytest.raises(ValueError):
        Action(ActionType.SET_FROM_ORIGINAL_ROW, {"target_field": "narration"})

    with pytest.raises(ValueError):
        Action(ActionType.APPEND_FROM_ORIGINAL_ROW, {})
    with pytest.raises(ValueError):
        Action(ActionType.APPEND_FROM_ORIGINAL_ROW, {"source_key": "备注"})
    with pytest.raises(ValueError):
        Action(ActionType.APPEND_FROM_ORIGINAL_ROW, {"target_field": "narration"})

    with pytest.raises(ValueError):
        Action(
            ActionType.APPEND_FROM_ORIGINAL_ROW,
            {"source_key": "备注", "target_field": "source_account"},
        )
    with pytest.raises(ValueError):
        Action(
            ActionType.APPEND_FROM_ORIGINAL_ROW,
            {"source_key": "备注", "target_field": "destination_account"},
        )

    Action(
        ActionType.SET_FROM_ORIGINAL_ROW,
        {"source_key": "金额", "target_field": "narration"},
    )
    Action(
        ActionType.APPEND_FROM_ORIGINAL_ROW,
        {"source_key": "备注", "target_field": "narration"},
    )
