"""Saved entries keep the importer, source file, row number, and txnid."""

from decimal import Decimal
from pathlib import Path

from beancount.parser.printer import format_entry
from openpyxl import Workbook

from beanquick.importers.beancount_entry_factory import BeancountEntryFactory
from beanquick.importers.plugins.china.alipay import AlipayCSVImporter
from beanquick.importers.plugins.china.wechat import WeChatImporter


def _wechat_bill(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["微信支付账单明细"])
    sheet.append(
        [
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
    )
    sheet.append(
        ["2026-12-01 09:15:22", "转账", "李四", "/", "收入", "¥88.00", "零钱", "已存入零钱", "4200000001", "", ""]
    )
    workbook.save(path)


def _alipay_bill(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "支付宝交易记录明细",
                "交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,交易状态",
                "2026-12-02 12:30:01,,星巴克,,拿铁,支出,12.50,余额,交易成功",
            ]
        ),
        encoding="utf-8",
    )


def _entry(transaction):
    return BeancountEntryFactory.create_transaction(
        transaction,
        transaction.metadata["source_account"],
        transaction.metadata["destination_account"],
    )


def test_wechat_entry_keeps_filing_metadata(tmp_path):
    bill = tmp_path / "wechat_filing.xlsx"
    _wechat_bill(bill)
    transaction = WeChatImporter().extract(str(bill))[0]
    entry = _entry(transaction)
    printed = format_entry(entry)

    assert entry.meta["txnid"] == "4200000001"
    assert entry.meta["importer"] == "WeChatImporter"
    assert entry.meta["source"] == "wechat_filing.xlsx"
    assert entry.meta["row"] == Decimal("3")
    assert 'txnid: "4200000001"' in printed
    assert 'importer: "WeChatImporter"' in printed
    assert 'source: "wechat_filing.xlsx"' in printed
    assert "row: 3" in printed


def test_alipay_entry_keeps_filing_metadata(tmp_path):
    bill = tmp_path / "alipay_filing.csv"
    _alipay_bill(bill)
    transaction = AlipayCSVImporter().extract(str(bill))[0]
    entry = _entry(transaction)
    printed = format_entry(entry)

    assert "txnid" not in entry.meta
    assert entry.meta["importer"] == "AlipayCSVImporter"
    assert entry.meta["source"] == "alipay_filing.csv"
    assert entry.meta["row"] == Decimal("3")
    assert 'importer: "AlipayCSVImporter"' in printed
    assert 'source: "alipay_filing.csv"' in printed
    assert "row: 3" in printed
