"""Importer registration survives a broken WeChat import."""

import importlib.abc
import sys

from beanquick.importers.core.registry import ImporterRegistry


class _BrokenWechatFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == "beanquick.importers.plugins.china.wechat":
            raise ImportError("wechat broken")
        return None


def test_broken_wechat_import_still_registers_alipay():
    saved = sys.modules.pop("beanquick.importers.plugins.china.wechat", None)
    finder = _BrokenWechatFinder()
    sys.meta_path.insert(0, finder)
    try:
        registry = ImporterRegistry.__new__(ImporterRegistry)
        registry._importers = []
        registry._importer_classes = {}
        registry._register_fallback_importers()
        names = [importer.__class__.__name__ for importer in registry._importers]
    finally:
        sys.meta_path.remove(finder)
        if saved is not None:
            sys.modules["beanquick.importers.plugins.china.wechat"] = saved

    assert "AlipayCSVImporter" in names
    assert "WeChatImporter" not in names
