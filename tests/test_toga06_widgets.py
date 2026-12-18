"""Toga 0.6 widget construction checks."""

import toga
from toga.sources import ListSource
from toga.style import Pack
from toga.style.pack import COLUMN

from beanquick.ui.custom_widgets import get_all_widgets
from beanquick.ui.importer.transaction_review.transaction_table import TransactionTable


def test_toga_06_tables_and_margin():
    widgets = get_all_widgets()
    assert "Table" in widgets

    try:
        Pack(direction=COLUMN, padding=10)
    except TypeError:
        pass
    else:
        raise AssertionError("Pack padding should be rejected on Toga 0.6")
    Pack(direction=COLUMN, margin=10)

    app = toga.App("Beanquick", "com.twobitsware.beanquick.toga06")
    app.factory.Table = widgets["Table"].widget_class
    source = ListSource(
        accessors=["name", "amount"],
        data=[{"name": "rent", "amount": "12.50"}],
    )
    table = toga.Table(columns=["Name", "Amount"], data=source)
    assert len(table.columns) == 2
    assert len(table.data) == 1
    assert table._impl.native_table.numberOfRows == 1

    review = TransactionTable([]).create_table()
    assert len(review.columns) == 5

    from toga.sources import AccessorColumn

    topics = toga.Table(
        columns=[AccessorColumn("Help Topic", "name")],
        data=[{"name": "Manual", "path": "manual.md"}],
    )
    assert len(topics.columns) == 1
    assert topics.data[0].name == "Manual"
