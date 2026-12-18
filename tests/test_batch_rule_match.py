"""Batch mode must still find a match past the first 10 cached rules."""

from datetime import date
from decimal import Decimal

from beanquick.importers.core.data import TransactionData
from beanquick.importers.rules import TransactionRule
from beanquick.importers.rules.rule_components import (
    Condition,
    ConditionsBlock,
    Field,
    LogicalOperator,
    Operator,
)
from beanquick.importers.rules.sqlite_rule_matcher import SQLiteRuleMatcher
from beanquick.importers.rules.storage.sqlite_repository import SQLiteRuleRepository


def _rule(name: str, payee: str, priority: int) -> TransactionRule:
    rule = TransactionRule(
        name=name,
        conditions_block=ConditionsBlock(
            operator=LogicalOperator.ALL,
            conditions=[Condition(Field.PAYEE, Operator.EQUALS, payee)],
        ),
    )
    rule.priority = priority
    return rule


def test_batch_mode_returns_match_past_the_first_ten_rules(tmp_path):
    repository = SQLiteRuleRepository("test", tmp_path / "rules.db")
    for index in range(10):
        repository.save_rule(_rule(f"miss-{index}", "nobody", priority=10))
    match = _rule("cafe", "Cafe", priority=1)
    repository.save_rule(match)

    matcher = SQLiteRuleMatcher(repository)
    matcher.start_batch_mode()
    transaction = TransactionData(
        date=date(2026, 12, 1),
        payee="Cafe",
        narration="",
        amount=Decimal("1.00"),
        currency="CNY",
    )

    found = matcher.find_first_matching_rule(transaction)

    assert found is not None
    assert found.rule_id == match.rule_id


def test_pattern_query_returns_only_the_requested_number_of_matches(tmp_path):
    repository = SQLiteRuleRepository("test", tmp_path / "rules.db")
    for index in range(4):
        repository.save_rule(_rule(f"other-{index}", "other", priority=10))
    for index in range(3):
        repository.save_rule(_rule(f"cafe-{index}", "cafe-shop", priority=1))

    matcher = SQLiteRuleMatcher(repository)
    found = matcher.query_rules_by_pattern("cafe", Field.PAYEE, limit=2)

    assert len(found) == 2
    assert all(rule.name.startswith("cafe-") for rule in found)
