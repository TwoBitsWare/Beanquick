"""Review gaps: open accounts, WeChat guesses, Alipay ids, and success counts."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook

from beanquick.importers.beancount_entry_factory import BeancountEntryFactory
from beanquick.importers.core.data import TransactionData, rejected_transaction
from beanquick.importers.plugins.china.alipay import AlipayCSVImporter
from beanquick.importers.plugins.china.wechat import WeChatImporter
from beanquick.ui.importer.inspector.form_validator import FormValidator
from beanquick.ui.importer.transaction_review.models import SuccessData, TransactionDisplayData


def _display(destination: str | None, metadata: dict | None = None) -> TransactionDisplayData:
    return TransactionDisplayData(
        transaction_data=TransactionData(
            date=date(2026, 12, 2),
            payee="星巴克",
            narration="拿铁",
            amount=Decimal("12.50"),
            currency="CNY",
            metadata=metadata or {"transaction_direction": "支出"},
        ),
        source_account="Assets:WeChat",
        destination_account=destination,
    )


def test_an_unopened_account_is_not_ready():
    row = _display("Expenses:Shopping")
    row.set_validator(FormValidator(open_accounts={"Assets:WeChat", "Expenses:Food"}))
    row.refresh_status()

    assert row.status_label == "Review"
    assert row.get_validation_result().is_valid is False

    row.update_destination_account("Expenses:NotOpen")
    assert row.status_label == "Review"
    assert row.destination_account == "Expenses:NotOpen"


def test_an_open_account_stays_ready():
    row = _display("Expenses:Food")
    row.set_validator(FormValidator(open_accounts={"Assets:WeChat", "Expenses:Food"}))
    row.refresh_status()

    assert row.status_label == "Ready"


def test_wechat_expense_does_not_guess_a_destination(tmp_path):
    bill = tmp_path / "wechat.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["微信支付账单明细"])
    sheet.append(
        ["交易时间", "交易类型", "交易对方", "商品", "收/支", "金额(元)", "支付方式", "当前状态", "交易单号", "商户单号", "备注"]
    )
    sheet.append(["2026-12-02 12:30:01", "商户消费", "星巴克", "拿铁", "支出", "¥12.50", "零钱", "支付成功", "4200000002", "", ""])
    workbook.save(bill)

    expense = WeChatImporter().extract(str(bill))[0]
    assert expense.metadata["source_account"] == "Assets:WeChat"
    assert "destination_account" not in expense.metadata


def test_alipay_keeps_the_statement_transaction_id(tmp_path):
    bill = tmp_path / "alipay.csv"
    bill.write_text(
        "\n".join(
            [
                "支付宝交易记录明细",
                "交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,交易状态,交易订单号",
                "2026-12-01 09:15:22,,张三,,工资,收入,88.00,余额,交易成功,20261201001",
            ]
        ),
        encoding="utf-8",
    )

    income = AlipayCSVImporter().extract(str(bill))[0]
    entry = BeancountEntryFactory.create_transaction(
        income,
        income.metadata["source_account"],
        income.metadata["destination_account"],
    )

    assert income.metadata["transaction_id"] == "20261201001"
    assert entry.meta["txnid"] == "20261201001"


def test_success_counts_rejected_and_already_imported_apart_from_saved():
    rejected = TransactionDisplayData(
        transaction_data=rejected_transaction(
            payee="咖啡",
            error="bad amount",
            original_row={"金额(元)": "nope"},
            source_file="wechat.xlsx",
            importer="WeChatImporter",
            raw_amount="nope",
        )
    )
    rows = [
        _display("Expenses:Food"),
        _display("Expenses:Food"),
        rejected,
        _display(None),
    ]
    success = SuccessData.from_transactions(
        rows,
        source_file_path="/tmp/wechat.xlsx",
        saved_file_path="/tmp/main.beancount",
        saved_count=1,
        already_imported=1,
    )
    payload = success.to_dict()

    assert payload["saved_count"] == 1
    assert payload["already_imported"] == 1
    assert payload["rejected_count"] == 1
    assert payload["unfinished_count"] == 1
