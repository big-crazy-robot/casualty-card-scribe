"""The card as data: one flat record per recording, in the same shape as the ground truth.

A card is a dict with the key ``file``, one key per form field (text fields hold a string, checkboxes a
bool) and ``injury_boxes`` (a list of body-map region names). A blank string, ``False`` or an empty list
means "the handover never said it".
"""

import json
from functools import cache
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"
BLANK_PDF = DATA_DIR / "tccc-card-blank.pdf"
TRUTH_FILE = DATA_DIR / "output-true-values.json"

Card = dict[str, str | bool | list[str]]


@cache
def field_map() -> dict[str, dict[str, str]]:
    """The supplied map: card key -> PDF field name, for fields, back-page repeats and body regions."""
    return json.loads((DATA_DIR / "field_map.json").read_text(encoding="utf-8"))


def field_keys() -> list[str]:
    return list(field_map()["fields"])


def region_names() -> list[str]:
    return list(field_map()["injury_boxes"])


@cache
def checkbox_keys() -> frozenset[str]:
    """Card keys that are checkboxes on the form (their value is a bool, not text)."""
    checkbox_names = set()
    with pymupdf.open(BLANK_PDF) as doc:
        for page in doc:
            for widget in page.widgets():
                if widget.field_type == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                    checkbox_names.add(widget.field_name)
    return frozenset(key for key, name in field_map()["fields"].items() if name in checkbox_names)


def blank_card(file: str) -> Card:
    card: Card = {"file": file}
    for key in field_keys():
        card[key] = False if key in checkbox_keys() else ""
    card["injury_boxes"] = []
    return card


def load_truth() -> dict[str, Card]:
    records = json.loads(TRUTH_FILE.read_text(encoding="utf-8"))
    return {record["file"]: record for record in records}


def card_path(cards_dir: Path, file: str) -> Path:
    return cards_dir / (Path(file).stem + ".json")


def save_card(card: Card, cards_dir: Path) -> Path:
    cards_dir.mkdir(parents=True, exist_ok=True)
    path = card_path(cards_dir, str(card["file"]))
    path.write_text(json.dumps(card, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def load_cards(cards_dir: Path) -> dict[str, Card]:
    cards = (json.loads(path.read_text(encoding="utf-8")) for path in sorted(cards_dir.glob("*.json")))
    return {card["file"]: card for card in cards}
