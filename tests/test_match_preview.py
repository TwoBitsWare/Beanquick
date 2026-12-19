"""The picker names real formats, and a match names the importer and headers."""

from beanquick.importers.core.registry import importer_registry
from beanquick.importers.match_preview import (
    identification_headers,
    match_status_text,
    match_window_title,
    picker_file_types,
    statement_file_hint,
    unmatched_file_message,
    unsupported_format_message,
)
from beanquick.importers.plugins.china.alipay import AlipayCSVImporter
from beanquick.importers.plugins.china.wechat import WeChatImporter


def test_registered_importers_do_not_offer_pdf():
    supported = importer_registry.get_supported_file_types()

    assert ".pdf" not in supported
    assert picker_file_types(supported) == ["csv", "xlsx"]
    assert statement_file_hint(supported) == "Select a CSV or Excel statement file to convert."
    assert "PDF" not in unsupported_format_message(".pdf", supported)


def test_alipay_match_names_the_importer_and_headers():
    importer = AlipayCSVImporter()
    message = match_status_text(importer, "alipay.csv")

    assert importer.name in message
    assert "alipay.csv" in message
    assert "Continue" not in message
    assert identification_headers(importer) == AlipayCSVImporter.IDENTIFICATION_HEADERS
    for header in AlipayCSVImporter.IDENTIFICATION_HEADERS:
        assert header in message
    assert match_window_title(importer.name, "alipay.csv") == (
        "Beanquick Importer — Alipay CSV Importer — alipay.csv"
    )


def test_wechat_match_names_the_importer_and_headers():
    importer = WeChatImporter()
    message = match_status_text(importer, "wechat.xlsx")

    assert importer.name in message
    assert "wechat.xlsx" in message
    assert "Continue" not in message
    for header in WeChatImporter.IDENTIFICATION_HEADERS:
        assert header in message


def test_unmatched_file_lists_the_registered_importers():
    names = [importer.name for importer in importer_registry.get_importers()]
    message = unmatched_file_message("notes.txt", names)

    assert "CMB" not in message
    assert "Alipay CSV Importer" in message
    assert "WeChat Importer" in message
