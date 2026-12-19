"""The last include file is selected again for the same importer."""

from beanquick.importers.last_include import (
    last_include_file,
    load_include_memory,
    remember_include_file,
    save_include_memory,
)


def test_a_remembered_include_is_used_only_when_it_is_still_included():
    memory = remember_include_file({}, "we_chat", "/ledger/wechat.beancount")
    choices = ["/ledger/main.beancount", "/ledger/wechat.beancount"]

    assert last_include_file(memory, "we_chat", choices) == "/ledger/wechat.beancount"
    assert last_include_file(memory, "alipay", choices) is None
    assert last_include_file(memory, "we_chat", ["/ledger/main.beancount"]) is None


def test_include_memory_round_trips_through_a_file(tmp_path):
    path = tmp_path / "last_include.json"
    save_include_memory(path, remember_include_file({}, "we_chat", "/ledger/wechat.beancount"))
    loaded = load_include_memory(path)

    assert loaded["we_chat"] == "/ledger/wechat.beancount"
    assert load_include_memory(tmp_path / "missing.json") == {}
