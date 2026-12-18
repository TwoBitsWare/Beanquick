"""Save refuses a preview that still contains a failed row."""

from datetime import date
from decimal import Decimal

import pytest

from beanquick.importers.beancount_entry_factory import (
    BeancountEntryFactory,
    account_if_valid,
)
from beanquick.importers.core.data import TransactionData
from beanquick.importers.core.exceptions import InvalidAccountError
from beanquick.ui.importer.inspector.preview_text import UnsavablePreview, text_for_save


ENTRY = """2026-12-02 * "星巴克" "拿铁"
  Assets:Alipay  -12.50 CNY
  Expenses:Unknown  12.50 CNY"""

ERROR = """; Invalid Destination Account
; The destination account 'Expenses:餐饮美食' is not valid.
;
; Suggestion: Use a legal account name."""


def test_account_if_valid_accepts_only_beancount_names():
    assert account_if_valid("Expenses:餐饮美食") is None
    assert account_if_valid("Expenses:Unknown") == "Expenses:Unknown"
    assert account_if_valid("  Expenses:Food  ") == "Expenses:Food"
    assert account_if_valid(None) is None
    assert account_if_valid("   ") is None


def test_create_transaction_rejects_an_illegal_account():
    transaction = TransactionData(
        date=date(2026, 12, 3),
        payee="面馆",
        narration="牛肉面",
        amount=Decimal("28.00"),
        currency="CNY",
    )
    with pytest.raises(InvalidAccountError):
        BeancountEntryFactory.create_transaction(
            transaction,
            "Assets:Alipay",
            "Expenses:餐饮美食",
        )


def test_text_for_save_returns_a_real_entry():
    assert text_for_save(ENTRY) == ENTRY


def test_text_for_save_refuses_a_preview_that_includes_an_error():
    with pytest.raises(UnsavablePreview):
        text_for_save(f"{ENTRY}\n\n{ERROR}")


def test_text_for_save_refuses_an_error_only_preview():
    with pytest.raises(UnsavablePreview):
        text_for_save(ERROR)


def test_text_for_save_refuses_the_empty_placeholder():
    with pytest.raises(UnsavablePreview):
        text_for_save("No transactions confirmed")
