"""Alipay income increases the Alipay asset account."""

from decimal import Decimal
from pathlib import Path

from beanquick.importers.beancount_entry_factory import BeancountEntryFactory
from beanquick.importers.plugins.china.alipay import AlipayCSVImporter


def _write_bill(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "支付宝交易记录明细",
                "交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,交易状态",
                "2026-12-01 09:15:22,,张三,,工资,收入,88.00,余额,交易成功",
                "2026-12-02 12:30:01,,星巴克,,拿铁,支出,12.50,余额,交易成功",
            ]
        ),
        encoding="utf-8",
    )


def _posting_number(entry, account: str) -> Decimal:
    matches = [posting.units.number for posting in entry.postings if posting.account == account]
    assert len(matches) == 1
    return matches[0]


def test_alipay_income_enters_the_wallet(tmp_path):
    bill = tmp_path / "alipay.csv"
    _write_bill(bill)

    transactions = AlipayCSVImporter().extract(str(bill))
    by_direction = {txn.metadata["transaction_direction"]: txn for txn in transactions}

    income = by_direction["收入"]
    income_entry = BeancountEntryFactory.create_transaction(
        income,
        income.metadata["source_account"],
        income.metadata["destination_account"],
    )
    assert _posting_number(income_entry, "Assets:Alipay") == Decimal("88.00")
    assert _posting_number(income_entry, "Income:Alipay") == Decimal("-88.00")
    assert "txnid" not in income_entry.meta

    expense = by_direction["支出"]
    expense_entry = BeancountEntryFactory.create_transaction(
        expense,
        expense.metadata["source_account"],
        expense.metadata["destination_account"],
    )
    assert _posting_number(expense_entry, "Assets:Alipay") == Decimal("-12.50")
    assert _posting_number(expense_entry, "Expenses:Unknown") == Decimal("12.50")


def test_alipay_illegal_category_is_not_an_account(tmp_path):
    bill = tmp_path / "alipay.csv"
    bill.write_text(
        "\n".join(
            [
                "支付宝交易记录明细",
                "交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,交易状态",
                "2026-12-03 18:00:00,餐饮美食,面馆,,牛肉面,支出,28.00,余额,交易成功",
            ]
        ),
        encoding="utf-8",
    )

    transactions = AlipayCSVImporter().extract(str(bill))
    assert len(transactions) == 1
    expense = transactions[0]
    assert expense.metadata["transaction_category"] == "餐饮美食"
    assert expense.metadata["source_account"] == "Assets:Alipay"
    assert "destination_account" not in expense.metadata


def test_alipay_bad_date_or_amount_stays_in_the_list(tmp_path):
    bill = tmp_path / "alipay.csv"
    bill.write_text(
        "\n".join(
            [
                "支付宝交易记录明细",
                "交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,交易状态",
                "2026-12-01 09:15:22,,张三,,工资,收入,88.00,余额,交易成功",
                "not-a-date,,面馆,,牛肉面,支出,28.00,余额,交易成功",
                "2026-12-03 18:00:00,,咖啡,,拿铁,支出,abc,余额,交易成功",
            ]
        ),
        encoding="utf-8",
    )

    transactions = AlipayCSVImporter().extract(str(bill))
    good = [txn for txn in transactions if not (txn.metadata or {}).get("row_error")]
    rejected = [txn for txn in transactions if (txn.metadata or {}).get("row_error")]

    assert len(good) == 1
    assert good[0].metadata["destination_account"] == "Assets:Alipay"
    assert len(rejected) == 2
    assert rejected[0].metadata["raw_date"] == "not-a-date"
    assert rejected[1].metadata["raw_amount"] == "abc"
    assert "destination_account" not in rejected[0].metadata
    assert rejected[0].metadata["original_row"]["交易对方"] == "面馆"
