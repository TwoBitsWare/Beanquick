"""Editing payee or narration updates the review table cells."""

from datetime import date
from decimal import Decimal

from toga.sources import ListSource

from beanquick.importers.core.data import TransactionData
from beanquick.ui.importer.transaction_review.models import TransactionDisplayData
from beanquick.ui.importer.transaction_review.transaction_table import TransactionTable


def _row() -> TransactionDisplayData:
    return TransactionDisplayData(
        transaction_data=TransactionData(
            date=date(2026, 12, 1),
            payee="星巴克",
            narration="拿铁",
            amount=Decimal("12.50"),
            currency="CNY",
            metadata={"transaction_direction": "支出"},
        ),
        source_account="Assets:WeChat",
        destination_account="Expenses:Food",
    )


def test_payee_and_narration_edits_refresh_the_table_cells():
    display = _row()
    table = TransactionTable([display])
    table._data_store = ListSource(
        accessors=["status", "date", "payee", "narration", "amount"],
        data=[],
    )
    table.populate_data([display])

    display.update_payee("Starbucks")
    display.update_narration("latte")

    row = table._data_store[0]
    assert row.payee == "Starbucks"
    assert row.narration == "latte"
    assert row.status == display.status_label
