"""Selecting a review row does not print the transaction."""

from beanquick.ui.importer.transaction_review.transaction_table import TransactionTable


class _Row:
    def __init__(self, transaction):
        self._transaction_ref = transaction


class _Widget:
    def __init__(self, row):
        self.selection = row


def test_selecting_a_row_does_not_print_the_transaction(capsys):
    table = TransactionTable.__new__(TransactionTable)
    table._selected_transaction = None
    table._on_selection_change = None
    table._data_store = None
    transaction = object()

    table._handle_selection_change(_Widget(_Row(transaction)))

    captured = capsys.readouterr()
    assert captured.out == ""
    assert table._selected_transaction is transaction
