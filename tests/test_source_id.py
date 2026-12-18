"""A source id on the entry is skipped when the ledger already has it."""

from datetime import date
from decimal import Decimal

from beanquick.importers.beancount_entry_factory import (
    BeancountEntryFactory,
    known_source_ids,
    omit_known_source_ids,
)
from beanquick.importers.core.data import TransactionData
from beanquick.ui.importer.transaction_review.models import SuccessData, TransactionDisplayData


def _transaction(source_id: str | None) -> TransactionData:
    metadata = {"transaction_id": source_id} if source_id is not None else {}
    return TransactionData(
        date=date(2026, 12, 1),
        payee="面馆",
        narration="beef",
        amount=Decimal("12.50"),
        currency="CNY",
        metadata=metadata,
    )


def _entry(source_id: str | None):
    return BeancountEntryFactory.create_transaction(
        _transaction(source_id),
        "Assets:WeChat",
        "Expenses:Food",
    )


def test_a_blank_source_id_is_not_written():
    entry = _entry("  ")
    assert "txnid" not in entry.meta


def test_known_source_ids_are_omitted_from_the_save():
    first = _entry("4200000001")
    second = _entry("4200000002")
    repeat = _entry("4200000001")
    fresh, skipped = omit_known_source_ids([second, repeat], known_source_ids([first]))

    assert skipped == 1
    assert [entry.meta.get("txnid") for entry in fresh] == ["4200000002"]


def test_success_counts_saved_rows_separately_from_extracted_rows():
    rows = [
        TransactionDisplayData(transaction_data=_transaction("1"), destination_account="Expenses:Food", source_account="Assets:WeChat"),
        TransactionDisplayData(transaction_data=_transaction("2")),
        TransactionDisplayData(transaction_data=_transaction("3")),
    ]
    success = SuccessData.from_transactions(
        rows,
        source_file_path="/tmp/wechat.xlsx",
        saved_file_path="/tmp/main.beancount",
        saved_count=1,
        already_imported=1,
    )
    payload = success.to_dict()

    assert payload["transaction_count"] == 3
    assert payload["saved_count"] == 1
    assert payload["already_imported"] == 1
    assert payload["transaction_count"] - payload["saved_count"] == 2
