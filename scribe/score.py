"""Score produced cards against the ground truth.

Every form field of every card lands in exactly one outcome:

- ``correct``  - the handover gave a value and the card holds the same value;
- ``wrong``    - the handover gave a value and the card holds a different one;
- ``missed``   - the handover gave a value and the card is blank;
- ``invented`` - the handover gave nothing and the card holds a value (the dangerous error);
- ``blank``    - both blank.

Headline: **recall** = correct / (correct + wrong + missed) - of the values the handover gave, how many
the card got right. Beside it: the number of invented values, **precision** = correct / everything the
card filled, and plain accuracy over all fields (flattering, because most fields are blank on purpose).

The free-text notes field and the body map are scored separately: notes by text similarity, the body
map as precision and recall over ticked regions. A recording with no card counts as a blank card.
"""

import json
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from scribe.card import Card, blank_card, field_keys, load_cards, load_truth

NOTES = "notes"
# The prompt was iterated only against the errors of these recordings; the rest were scored once, at the
# end. The split is not airtight: a few examples in the prompt come from an early skim of the whole
# ground truth (README, "Rough edges").
TUNE_COUNT = 15

GROUP_PREFIXES = {
    "identity": ("battle_roster", "name", "last4", "gender_", "date", "time", "service", "unit", "allergies"),
    "evac": ("evac_",),
    "mechanism": ("mechanism_",),
    "tourniquets": ("tq_",),
    "vital signs": ("signs_",),
    "treatments": ("dressing_", "airway_", "breathing_"),
    "medication": ("fluid_", "blood_", "analgesic_", "antibiotic_", "other_med_"),
    "other care": ("combat_pill_pack", "eye_shield", "splint", "hypothermia_"),
    "first responder": ("first_responder_",),
}


def group_of(key: str) -> str:
    for group, prefixes in GROUP_PREFIXES.items():
        if key.startswith(prefixes):
            return group
    raise KeyError(f"field {key!r} belongs to no score group")


def normalise(value: str | bool) -> str | bool:
    """Text is compared ignoring case and spacing; checkboxes as they are."""
    return " ".join(value.casefold().split()) if isinstance(value, str) else value


def outcome(truth: str | bool, got: str | bool) -> str:
    truth, got = normalise(truth), normalise(got)
    if truth:
        if not got:
            return "missed"
        return "correct" if got == truth else "wrong"
    return "invented" if got else "blank"


def metrics(counts: Counter) -> dict[str, float | int]:
    stated = counts["correct"] + counts["wrong"] + counts["missed"]
    filled = counts["correct"] + counts["wrong"] + counts["invented"]
    total = stated + counts["invented"] + counts["blank"]
    return {
        "recall": counts["correct"] / stated if stated else 1.0,
        "precision": counts["correct"] / filled if filled else 1.0,
        "all_fields_accuracy": (counts["correct"] + counts["blank"]) / total if total else 1.0,
        "stated": stated,
        **{name: counts[name] for name in ("correct", "wrong", "missed", "invented")},
    }


def notes_similarity(truth: str, got: str) -> float:
    return SequenceMatcher(None, normalise(truth), normalise(got)).ratio()


def score_set(truth: dict[str, Card], cards: dict[str, Card], files: list[str]) -> dict:
    """Score the given recordings; ``cards`` may lack some of them."""
    keys = [key for key in field_keys() if key != NOTES]
    total, by_group, by_field = Counter(), {}, {}
    errors = []
    notes_scores = []
    regions = Counter()
    exact_body_maps = 0

    for file in files:
        want, got = truth[file], cards.get(file) or blank_card(file)
        for key in keys:
            result = outcome(want[key], got[key])
            total[result] += 1
            by_group.setdefault(group_of(key), Counter())[result] += 1
            by_field.setdefault(key, Counter())[result] += 1
            if result not in ("correct", "blank"):
                errors.append(
                    {"file": file, "field": key, "kind": result, "truth": want[key], "got": got[key]}
                )
        if want[NOTES] or got[NOTES]:
            notes_scores.append(notes_similarity(want[NOTES], got[NOTES]))
        want_regions, got_regions = set(want["injury_boxes"]), set(got["injury_boxes"])
        regions["correct"] += len(want_regions & got_regions)
        regions["missed"] += len(want_regions - got_regions)
        regions["invented"] += len(got_regions - want_regions)
        exact_body_maps += want_regions == got_regions

    ticked = regions["correct"] + regions["invented"]
    stated_regions = regions["correct"] + regions["missed"]
    return {
        "recordings": len(files),
        "cards_produced": sum(file in cards for file in files),
        "fields": metrics(total),
        "groups": {group: metrics(counts) for group, counts in by_group.items()},
        "worst_fields": [
            {"field": key, **metrics(counts)}
            for key, counts in sorted(
                by_field.items(),
                key=lambda item: -(item[1]["wrong"] + item[1]["missed"] + item[1]["invented"]),
            )[:10]
        ],
        "notes": {
            "mean_similarity": sum(notes_scores) / len(notes_scores) if notes_scores else 1.0,
            "exact": sum(score == 1.0 for score in notes_scores),
            "cards_with_notes": len(notes_scores),
        },
        "body_map": {
            "recall": regions["correct"] / stated_regions if stated_regions else 1.0,
            "precision": regions["correct"] / ticked if ticked else 1.0,
            "exact_cards": exact_body_maps,
            **{name: regions[name] for name in ("correct", "missed", "invented")},
        },
        "errors": errors,
    }


def tune_and_held_out(files: list[str]) -> tuple[list[str], list[str]]:
    """File names are random three-letter codes, so the first 15 alphabetically are an arbitrary sample."""
    ordered = sorted(files)
    return ordered[:TUNE_COUNT], ordered[TUNE_COUNT:]


def score(cards_dir: Path) -> dict:
    truth, cards = load_truth(), load_cards(cards_dir)
    tune, held_out = tune_and_held_out(list(truth))
    return {
        "all": score_set(truth, cards, sorted(truth)),
        "tuned_on": score_set(truth, cards, tune),
        "held_out": score_set(truth, cards, held_out),
    }


def _line(label: str, m: dict) -> str:
    return (
        f"{label:<16} recall {m['recall']:6.1%}   precision {m['precision']:6.1%}   "
        f"stated {m['stated']:>4}  correct {m['correct']:>4}  wrong {m['wrong']:>3}  "
        f"missed {m['missed']:>3}  invented {m['invented']:>3}"
    )


def report(result: dict) -> str:
    lines = []
    for name, title in (("all", "ALL RECORDINGS"), ("tuned_on", "TUNED ON"), ("held_out", "HELD OUT")):
        part = result[name]
        notes, body = part["notes"], part["body_map"]
        lines += [
            f"== {title}: {part['cards_produced']} cards of {part['recordings']} recordings ==",
            _line("form fields", part["fields"]),
            f"{'':<16} accuracy over all fields, blanks included: "
            f"{part['fields']['all_fields_accuracy']:.1%}",
            f"{'body map':<16} recall {body['recall']:6.1%}   precision {body['precision']:6.1%}   "
            f"cards with the exact map: {body['exact_cards']}",
            f"{'notes':<16} mean similarity {notes['mean_similarity']:.1%}, "
            f"exact {notes['exact']} of {notes['cards_with_notes']}",
            "",
        ]
    lines.append("== BY GROUP (all recordings) ==")
    lines += [_line(group, m) for group, m in result["all"]["groups"].items()]
    lines += ["", "== WORST FIELDS (all recordings) =="]
    lines += [_line(row["field"][:16], row) for row in result["all"]["worst_fields"]]
    return "\n".join(lines)


def run(cards_dir: Path, out_file: Path) -> dict:
    result = score(cards_dir)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(report(result))
    return result
