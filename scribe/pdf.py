"""Fill the blank TCCC form from a card, and read a filled form back."""

from pathlib import Path

import pymupdf

from scribe.card import BLANK_PDF, Card, field_map


def pdf_values(card: Card) -> dict[str, str | bool]:
    """PDF field name -> value, for every filled value of the card."""
    fmap = field_map()
    values: dict[str, str | bool] = {}
    for section in ("fields", "repeated_on_back"):
        for key, pdf_name in fmap[section].items():
            if card[key]:
                values[pdf_name] = card[key]
    for region in card["injury_boxes"]:
        values[fmap["injury_boxes"][region]] = True
    return values


def fill_pdf(card: Card, out_path: Path) -> None:
    values = pdf_values(card)
    with pymupdf.open(BLANK_PDF) as doc:
        for page in doc:
            for widget in page.widgets():
                if widget.field_name in values:
                    widget.field_value = values.pop(widget.field_name)
                    widget.update()
        if values:
            raise ValueError(f"PDF has no field for: {sorted(values)}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(out_path)


def read_pdf(path: Path) -> dict[str, str | bool]:
    """PDF field name -> value, for every filled field of a form (checkboxes as True)."""
    values: dict[str, str | bool] = {}
    with pymupdf.open(path) as doc:
        for page in doc:
            for widget in page.widgets():
                value = widget.field_value
                if widget.field_type == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                    if value not in (False, "Off", "", None):
                        values[widget.field_name] = True
                elif value:
                    values[widget.field_name] = value
    return values
