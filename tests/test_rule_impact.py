"""A rule save reports matches, overwrites, and conflicting rule names."""

from datetime import date
from decimal import Decimal

from beanquick.importers.core.data import TransactionData
from beanquick.importers.rules import TransactionRule
from beanquick.importers.rules.impact import impact_for_rule, overwrites_row
from beanquick.importers.rules.rule_components import (
    Action,
    ActionType,
    Condition,
    ConditionsBlock,
    Field,
    LogicalOperator,
    Operator,
)
from beanquick.ui.importer.transaction_review.models import TransactionDisplayData


def _row(payee: str, destination: str | None) -> TransactionDisplayData:
    return TransactionDisplayData(
        transaction_data=TransactionData(
            date=date(2026, 12, 3),
            payee=payee,
            narration="lunch",
            amount=Decimal("28.00"),
            currency="CNY",
        ),
        destination_account=destination,
    )


def _rule(account: str, rule_id: str = "new") -> TransactionRule:
    return TransactionRule(
        rule_id=rule_id,
        name="Food",
        conditions_block=ConditionsBlock(
            operator=LogicalOperator.ALL,
            conditions=[Condition(Field.PAYEE, Operator.EQUALS, "面馆")],
        ),
        actions=[Action(ActionType.SET_DESTINATION_ACCOUNT, {"account": account})],
    )


class _Engine:
    def __init__(self, conflicts):
        self.conflicts = conflicts
        self.preview_calls = 0

    def detect_rule_conflicts_for_new_rule(self, rule):
        return self.conflicts

    def preview_rule_impact(self, rule, transactions):
        self.preview_calls += 1
        matched = sum(1 for transaction in transactions if rule.matches(transaction.transaction_data))
        return {
            "matching_transactions": matched,
            "total_transactions": len(transactions),
            "validation_errors": [],
        }


def test_same_account_is_not_an_overwrite():
    rule = _rule("Expenses:Food")
    assert overwrites_row(rule, _row("面馆", "Expenses:Food")) is False


def test_a_different_account_is_an_overwrite():
    rule = _rule("Expenses:Food")
    assert overwrites_row(rule, _row("面馆", "Expenses:Shopping")) is True


def test_an_empty_destination_is_not_an_overwrite():
    rule = _rule("Expenses:Food")
    assert overwrites_row(rule, _row("面馆", None)) is False


def test_a_non_matching_row_is_not_an_overwrite():
    rule = _rule("Expenses:Food")
    assert overwrites_row(rule, _row("星巴克", "Expenses:Shopping")) is False


def test_impact_sentence_names_matches_overwrites_and_conflicts():
    existing = TransactionRule(rule_id="old", name="Starbucks")
    engine = _Engine([(None, existing, "overlap")])
    rows = [
        _row("面馆", "Expenses:Shopping"),
        _row("面馆", None),
        _row("星巴克", "Expenses:Coffee"),
    ]
    impact = impact_for_rule(engine, _rule("Expenses:Food"), rows)

    assert impact.matched == 2
    assert impact.total == 3
    assert impact.overwritten == 1
    assert impact.conflict_names == ("Starbucks",)
    assert impact.needs_confirmation is True
    assert impact.sentence() == (
        "Matches 2 of 3 rows. "
        "Overwrites 1 row that already has a different value. "
        "Conflicts with Starbucks."
    )


def test_impact_with_no_rows_does_not_call_preview():
    engine = _Engine([])
    impact = impact_for_rule(engine, _rule("Expenses:Food"), [])

    assert engine.preview_calls == 0
    assert impact.sentence() == "Matches 0 of 0 rows. Overwrites no rows. No conflicting rules."
    assert impact.needs_confirmation is False
