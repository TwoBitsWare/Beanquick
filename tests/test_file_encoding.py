"""Encoding detection reports an empty file."""

import pytest

from beanquick.importers.core.exceptions import DataExtractionError
from beanquick.importers.importer_utils import detect_file_encoding


def test_empty_file_raises_data_extraction_error(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")

    with pytest.raises(DataExtractionError):
        detect_file_encoding(str(empty), "TestImporter")
