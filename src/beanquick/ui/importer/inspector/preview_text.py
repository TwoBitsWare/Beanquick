"""Turn a review preview into text that can be written to a ledger file."""


class UnsavablePreview(ValueError):
    """The preview contains rows that cannot be written."""


def text_for_save(preview_text: str) -> str:
    """Return preview text that is only Beancount entries.

    A paragraph whose lines all start with ';' is an error from the preview.
    Any such paragraph refuses the whole save.
    """
    if not preview_text or preview_text.strip() in ("", "No transactions confirmed"):
        raise UnsavablePreview("Nothing to save")

    paragraphs = [part for part in preview_text.split("\n\n") if part.strip()]
    errors: list[str] = []
    entries: list[str] = []
    for paragraph in paragraphs:
        lines = [line for line in paragraph.splitlines() if line.strip()]
        if lines and all(line.lstrip().startswith(";") for line in lines):
            errors.append(paragraph)
        else:
            entries.append(paragraph)

    if errors:
        count = len(errors)
        noun = "row" if count == 1 else "rows"
        raise UnsavablePreview(
            f"{count} {noun} cannot be saved. Fix them in the preview before saving."
        )
    if not entries:
        raise UnsavablePreview("Nothing to save")
    return "\n\n".join(entries)
