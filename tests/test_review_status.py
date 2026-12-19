"""A review row is Ready when its accounts are already valid."""

from datetime import date
from decimal import Decimal

from beanquick.importers.core.data import TransactionData, rejected_transaction
from beanquick.ui.importer.inspector.form_validator import FormValidator
from beanquick.ui.importer.transaction_review.models import (
    TransactionDisplayData,
    TransactionStatus,
    display_amount,
)


def _row(source: str | None, destination: str | None) -> TransactionDisplayData:
    return TransactionDisplayData(
        transaction_data=TransactionData(
            date=date(2026, 12, 1),
            payee="李四",
            narration="transfer",
            amount=Decimal("88.00"),
            currency="CNY",
        ),
        source_account=source,
        destination_account=destination,
    )


def test_complete_accounts_are_ready_before_an_edit():
    row = _row("Income:WeChat", "Assets:WeChat")
    row.set_validator(FormValidator())

    assert row.status == TransactionStatus.NEEDS_REVIEW
    row.refresh_status()

    assert row.status == TransactionStatus.COMPLETED
    assert row.status_label == "Ready"


def test_a_missing_destination_stays_in_review():
    row = _row("Assets:Alipay", None)
    row.set_validator(FormValidator())
    row.refresh_status()

    assert row.status == TransactionStatus.NEEDS_REVIEW
    assert row.status_label == "Review"


def test_a_rejected_row_stays_visible_and_unsaved():
    transaction = rejected_transaction(
        payee="星巴克",
        error="Invalid amount",
        original_row={"交易对方": "星巴克", "金额(元)": "nope"},
        source_file="wechat.xlsx",
        importer="WeChatImporter",
        raw_date="2026-12-02 12:30:01",
        raw_amount="nope",
    )
    row = TransactionDisplayData(transaction_data=transaction)
    row.set_validator(FormValidator())
    row.refresh_status()

    assert row.status_label == "Rejected"
    assert row.is_categorized is False
    assert row.status != TransactionStatus.COMPLETED


def test_back_returns_to_the_file_picker():
    from beanquick.ui.importer.transaction_review.view import TransactionTriageView

    calls = []
    view = TransactionTriageView.__new__(TransactionTriageView)
    view._on_back = lambda: calls.append("picker")
    view._on_back_pressed(None)

    assert calls == ["picker"]


def test_amount_shows_income_and_expense():
    expense = _row("Assets:WeChat", "Expenses:Food")
    expense.transaction_data.metadata = {"transaction_direction": "支出"}
    income = _row("Income:WeChat", "Assets:WeChat")
    income.transaction_data.metadata = {"transaction_direction": "收入"}

    assert display_amount(expense.transaction_data).strip() == "-88.00"
    assert display_amount(income.transaction_data).strip() == "+88.00"
