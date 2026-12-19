"""Remember the last include file chosen for each importer."""

import json
from pathlib import Path


def last_include_file(memory: dict, importer_id: str, choices: list[str]) -> str | None:
    """Return the remembered path when it is still one of the ledger includes."""
    if not importer_id:
        return None
    saved = memory.get(importer_id)
    if isinstance(saved, str) and saved in choices:
        return saved
    return None


def remember_include_file(memory: dict, importer_id: str, path: str) -> dict:
    updated = dict(memory)
    if importer_id and path:
        updated[importer_id] = path
    return updated


def load_include_memory(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_include_memory(path: Path, memory: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(memory, indent=2), encoding="utf-8")
