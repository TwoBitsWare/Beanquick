"""WeChat inflows increase Assets:WeChat."""

from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook

from beanquick.importers.beancount_entry_factory import BeancountEntryFactory
from beanquick.importers.plugins.china.wechat import WeChatImporter
from beanquick.ui.importer.transaction_review.factory import create_display_transactions


HEADERS = [
    "交易时间",
    "交易类型",
    "交易对方",
    "商品",
    "收/支",
    "金额(元)",
    "支付方式",
    "当前状态",
    "交易单号",
    "商户单号",
    "备注",
]


def _write_bill(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["微信支付账单明细"])
    sheet.append(HEADERS)
    sheet.append(["2026-12-01 09:15:22", "转账", "李四", "/", "收入", "¥88.00", "零钱", "已存入零钱", "4200000001", "", ""])
    sheet.append(["2026-12-02 12:30:01", "商户消费", "星巴克", "拿铁", "支出", "¥12.50", "零钱", "支付成功", "4200000002", "", ""])
    sheet.append(["2026-12-03 08:00:00", "零钱充值", "招商银行", "/", "中性交易", "¥200.00", "招商银行储蓄卡", "充值完成", "4200000003", "", ""])
    workbook.save(path)


def _posting_number(entry, account: str) -> Decimal:
    matches = [posting.units.number for posting in entry.postings if posting.account == account]
    assert len(matches) == 1
    return matches[0]


def test_wechat_income_and_neutral_enter_the_wallet(tmp_path):
    bill = tmp_path / "wechat_bill.xlsx"
    _write_bill(bill)
    importer = WeChatImporter()
    assert importer.identify(str(bill))

    transactions = importer.extract(str(bill))
    by_direction = {txn.metadata["transaction_direction"]: txn for txn in transactions}

    income = by_direction["收入"]
    income_entry = BeancountEntryFactory.create_transaction(
        income,
        income.metadata["source_account"],
        income.metadata["destination_account"],
    )
    assert _posting_number(income_entry, "Assets:WeChat") == Decimal("88.00")
    assert _posting_number(income_entry, "Income:WeChat") == Decimal("-88.00")
    assert income_entry.meta["txnid"] == "4200000001"

    displays = {
        display.transaction_data.metadata["transaction_direction"]: display
        for display in create_display_transactions(transactions)
    }
    assert displays["收入"].source_account == "Income:WeChat"
    assert displays["收入"].destination_account == "Assets:WeChat"
    assert displays["中性交易"].destination_account == "Assets:WeChat"

    neutral = by_direction["中性交易"]
    neutral_entry = BeancountEntryFactory.create_transaction(
        neutral,
        neutral.metadata["source_account"],
        neutral.metadata["destination_account"],
    )
    neutral_accounts = {posting.account for posting in neutral_entry.postings}
    assert "Expenses:Unknown" not in neutral_accounts
    assert _posting_number(neutral_entry, "Assets:WeChat") == Decimal("200.00")
    assert _posting_number(neutral_entry, "Equity:WeChat") == Decimal("-200.00")

    expense = by_direction["支出"]
    assert expense.metadata["source_account"] == "Assets:WeChat"
    assert "destination_account" not in expense.metadata


def test_wechat_bad_amount_stays_in_the_list(tmp_path):
    bill = tmp_path / "wechat_bill.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["微信支付账单明细"])
    sheet.append(HEADERS)
    sheet.append(["2026-12-01 09:15:22", "转账", "李四", "/", "收入", "¥88.00", "零钱", "已存入零钱", "4200000001", "", ""])
    sheet.append(["2026-12-02 12:30:01", "商户消费", "星巴克", "拿铁", "支出", "nope", "零钱", "支付成功", "4200000002", "", ""])
    workbook.save(bill)

    transactions = WeChatImporter().extract(str(bill))
    rejected = [txn for txn in transactions if (txn.metadata or {}).get("row_error")]

    assert len(transactions) == 2
    assert len(rejected) == 1
    assert rejected[0].metadata["raw_amount"] == "nope"
    assert rejected[0].metadata["original_row"]["交易对方"] == "星巴克"
    assert "destination_account" not in rejected[0].metadata
