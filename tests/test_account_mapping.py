"""A category maps onto an open account, and the first mapping is a rule."""

from datetime import date
from decimal import Decimal

from beanquick.importers.account_mapping import (
    account_if_open,
    clear_unopened_accounts,
    mapping_rule,
    rule_maps_category,
)
from beanquick.importers.core.data import TransactionData
from beanquick.ui.importer.transaction_review.models import TransactionDisplayData


def _row(destination: str, category: str) -> TransactionDisplayData:
    return TransactionDisplayData(
        transaction_data=TransactionData(
            date=date(2026, 12, 2),
            payee="面馆",
            narration="牛肉面",
            amount=Decimal("28.00"),
            currency="CNY",
            metadata={
                "transaction_category": category,
                "original_row": {"交易分类": category, "交易对方": "面馆"},
                "destination_account": destination,
            },
        ),
        source_account="Assets:Alipay",
        destination_account=destination,
    )


def test_a_legal_name_is_dropped_when_the_account_is_not_open():
    assert account_if_open("Expenses:Unknown", {"Expenses:Food"}) is None
    assert account_if_open("Expenses:Food", {"Expenses:Food"}) == "Expenses:Food"
    assert account_if_open("Expenses:Unknown", set()) == "Expenses:Unknown"


def test_clearing_an_unopened_guess_keeps_the_row_and_the_category():
    row = _row("Expenses:Unknown", "餐饮美食")
    clear_unopened_accounts(row, {"Assets:Alipay", "Expenses:Food"})

    assert row.destination_account is None
    assert row.source_account == "Assets:Alipay"
    assert row.transaction_data.metadata["suggested_account"] == "Expenses:Unknown"
    assert row.transaction_data.metadata["transaction_category"] == "餐饮美食"


def test_the_first_mapping_is_a_rule_for_the_category():
    transaction = _row("Expenses:Food", "餐饮美食").transaction_data
    rule = mapping_rule(transaction, "Expenses:Food")

    assert rule is not None
    assert rule.name == "餐饮美食 -> Expenses:Food"
    assert rule_maps_category(rule, "交易分类", "餐饮美食")
    assert rule.actions[0].parameters["account"] == "Expenses:Food"
