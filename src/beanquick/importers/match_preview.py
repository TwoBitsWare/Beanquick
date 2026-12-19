"""Copy for the statement picker and the importer match shown before triage."""

from __future__ import annotations

from collections.abc import Iterable, Sequence


FORMAT_LABELS = {
    ".csv": "CSV",
    ".xlsx": "Excel",
    ".pdf": "PDF",
}
PREFERRED_EXTENSIONS = (".csv", ".xlsx")


def dotted_extension(value: str) -> str:
    text = value.strip().lower()
    if not text:
        return ""
    return text if text.startswith(".") else f".{text}"


def ordered_extensions(supported_types: Iterable[str]) -> list[str]:
    found = {dotted_extension(item) for item in supported_types if dotted_extension(item)}
    ordered = [ext for ext in PREFERRED_EXTENSIONS if ext in found]
    ordered.extend(sorted(found.difference(ordered)))
    return ordered


def picker_file_types(supported_types: Iterable[str]) -> list[str]:
    return [ext.lstrip(".") for ext in ordered_extensions(supported_types)]


def format_names(supported_types: Iterable[str]) -> str:
    labels = [
        FORMAT_LABELS.get(ext, ext.lstrip(".").upper())
        for ext in ordered_extensions(supported_types)
    ]
    if not labels:
        return "statement"
    if len(labels) == 1:
        return labels[0]
    if len(labels) == 2:
        return f"{labels[0]} or {labels[1]}"
    return f"{', '.join(labels[:-1])}, or {labels[-1]}"


def statement_file_hint(supported_types: Iterable[str]) -> str:
    return f"Select a {format_names(supported_types)} statement file to convert."


def unsupported_format_message(extension: str, supported_types: Iterable[str]) -> str:
    supported = ordered_extensions(supported_types)
    listed = ", ".join(supported) if supported else "none"
    return (
        f"Unsupported file format '{extension}'. "
        f"Please select a {format_names(supported_types)} file.\n\n"
        f"Supported formats: {listed}"
    )


def identification_headers(importer) -> tuple[str, ...]:
    ordered = getattr(importer, "IDENTIFICATION_HEADERS", None)
    if ordered:
        return tuple(str(header) for header in ordered)
    headers = getattr(importer, "EXPECTED_HEADERS", ())
    return tuple(sorted(str(header) for header in headers))


def importer_display_name(importer) -> str:
    name = getattr(importer, "name", None)
    if name:
        return str(name)
    metadata = getattr(importer, "metadata", None)
    metadata_name = getattr(metadata, "name", None)
    if metadata_name:
        return str(metadata_name)
    return importer.__class__.__name__


def match_status_text(importer, filename: str) -> str:
    headers = identification_headers(importer)
    header_line = ", ".join(headers) if headers else "the file contents"
    return (
        f"{importer_display_name(importer)} · {filename}\n"
        f"Headers: {header_line}"
    )


def match_window_title(importer_name: str, filename: str | None = None) -> str:
    if filename:
        return f"Beanquick Importer — {importer_name} — {filename}"
    return f"Beanquick Importer — {importer_name}"


def unmatched_file_message(filename: str, importer_names: Sequence[str]) -> str:
    listed = ", ".join(importer_names) if importer_names else "a supported statement"
    return (
        f"No importer could be found for the selected file:\n{filename}\n\n"
        f"Please choose a file from: {listed}."
    )


def unidentified_file_message(filename: str, importer_names: Sequence[str], error: str) -> str:
    listed = ", ".join(importer_names) if importer_names else "a supported statement"
    return (
        f"Unable to identify the format of '{filename}'.\n\n"
        f"{error}\n\n"
        f"Please choose a file from: {listed}."
    )
