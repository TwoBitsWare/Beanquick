"""Rule account actions use the same autocomplete decision as the categorizer."""

from beanquick.importers.rules.rule_components import ActionType
from beanquick.ui.importer.inspector.rule_view.rule_management_container import (
    RuleManagementContainer,
)


def test_source_and_destination_actions_use_an_account_field():
    container = RuleManagementContainer(
        rule_engine=object(),
        on_rule_created=lambda rule: None,
        on_cancel=lambda: None,
        account_completer=object(),
    )

    assert container._action_needs_account_field(ActionType.SET_DESTINATION_ACCOUNT)
    assert container._action_needs_account_field(ActionType.SET_SOURCE_ACCOUNT)
    assert not container._action_needs_account_field(ActionType.SET_PAYEE)

    container._account_completer = None
    assert not container._action_needs_account_field(ActionType.SET_DESTINATION_ACCOUNT)
