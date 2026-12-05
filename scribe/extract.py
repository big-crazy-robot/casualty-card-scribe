"""Transcripts -> a filled card.

Two steps, on purpose:

1. **One model call** reads the transcripts of one recording and returns a ``Handover``: what was said,
   in a strict schema (the provider guarantees the shape). The model does the listening and the
   medical reading - corrections, phonetic alphabet, "lozenge" means fentanyl by mouth.
2. **Plain code** (``to_card``) turns the ``Handover`` into the card: slots, checkbox names, the form's
   own labels, the body map, value formats. Nothing here guesses; a value in a wrong format is blanked
   and reported.

Every item that would be dangerous if made up (injury, tourniquet, vital signs, medication) carries the
words it was heard in; ``drop_unsupported`` removes an item whose words are in neither transcript.

The model's raw answer is cached in ``output/extractions/`` under a hash of everything that was sent, so
a re-run costs nothing unless the prompt, the model or a transcript changed.
"""

import hashlib
import json
import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

from scribe.bodymap import BodyPart, Side, regions_for
from scribe.card import OUTPUT_DIR, ROOT, Card, blank_card

EXTRACTIONS_DIR = OUTPUT_DIR / "extractions"
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "anthropic/claude-sonnet-5.5"

Treatment = Literal[
    "dressing_hemostatic", "dressing_pressure", "dressing_other",
    "airway_intact", "airway_npa", "airway_cric", "airway_et_tube", "airway_sga",
    "breathing_o2", "breathing_needle_d", "breathing_chest_tube", "breathing_chest_seal",
    "combat_pill_pack", "eye_shield_right", "eye_shield_left", "splint", "hypothermia_prevention",
]  # fmt: skip
Mechanism = Literal[
    "artillery", "blunt", "burn", "fall", "grenade", "gsw", "ied", "landmine", "mvc", "rpg", "other"
]

QUOTE = "The exact words from a transcript that say this, copied without changes."


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Injury(Strict):
    location: str = Field(description='Where, as said, e.g. "left leg below knee", "both thighs".')
    description: str = Field(description='What, briefly, as said, e.g. "traumatic amputation", "GSW".')
    body_part: BodyPart = Field(description="The closest part from the list.")
    side: Side = Field(description='"none" when no side was said or the part has no side.')
    quote: str = Field(description=QUOTE)


class Tourniquet(Strict):
    site: Literal["right_arm", "left_arm", "right_leg", "left_leg", "junctional", "truncal"]
    type: str = Field(description='The device if named, e.g. "CAT", "SOFTT-W"; "" for just "tourniquet".')
    time: str = Field(description='HHMM when it went on; "" if not said or not known.')
    quote: str = Field(description=QUOTE)


class Vitals(Strict):
    time: str = Field(description='HHMM of this set of observations; "" if not said.')
    pulse_rate: str
    pulse_site: Literal["radial", "carotid", ""] = Field(description="Only if said for this pulse.")
    bp_systolic: str
    bp_diastolic: str
    resp_rate: str
    spo2: str = Field(description='"Sats"; the number only.')
    avpu: Literal["A", "V", "P", "U", ""] = Field(
        description="A alert, V responds to voice, P responds to pain, U unresponsive."
    )
    pain: Literal["", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]
    quote: str = Field(description=QUOTE)


class Medication(Strict):
    category: Literal["fluid", "blood", "analgesic", "antibiotic", "other"] = Field(
        description="analgesic is any pain relief (fentanyl, ketamine, morphine, ...); blood covers blood "
        "products such as plasma; TXA and anything else is other."
    )
    name: str = Field(description='The drug or product, e.g. "fentanyl", "TXA", "whole blood".')
    dose: str = Field(description='Number and unit: "800 mcg", "25 mg", "2 g", "1 L", "1 unit".')
    route: str = Field(description='"IV", "IO", "IM", "IN", "PO"; "OTFC" for a fentanyl lozenge.')
    time: str = Field(description='HHMM when given; "" if not said or not known.')
    quote: str = Field(description=QUOTE)


class Handover(Strict):
    """What one handover said. An empty string or an empty list means it was not said."""

    disagreements: list[str] = Field(
        description="Where the transcripts differ on a fact, and which reading was taken and why."
    )
    casualty_surname: str
    casualty_first_name: str
    last4: str = Field(description='The casualty\'s "last four" digits, only if given on their own.')
    battle_roster: str = Field(
        description='Two letters and four digits, e.g. "JS4417", only if a battle roster number is given.'
    )
    gender: Literal["M", "F", ""]
    service: str = Field(description='e.g. "Army", "RAF", "Royal Marines".')
    unit: str = Field(description='e.g. "1 Yorks", "3 Para".')
    allergies: str = Field(description='What the casualty is allergic to; "NKA" if said to have none.')
    date: str = Field(description='Date of injury as DD-MON-YY, e.g. "03-NOV-26".')
    time_of_injury: str = Field(description="HHMM.")
    evac: Literal["urgent", "priority", "routine", ""]
    mechanisms: list[Mechanism] = Field(
        description="Every mechanism of injury said; mvc is any vehicle crash."
    )
    mechanism_other_text: str = Field(description='Only with "other": what it was.')
    injuries: list[Injury]
    tourniquets: list[Tourniquet]
    vitals: list[Vitals] = Field(description="One entry per set of observations, in time order.")
    treatments: list[Treatment] = Field(description="Only what was actually done.")
    dressing_other_type: str = Field(description='Only with dressing_other: the dressing, e.g. "cling film".')
    hypothermia_prevention_type: str = Field(description='What was used, as said, e.g. "blizzard blanket".')
    medications: list[Medication] = Field(description="Only what was actually given.")
    other_notes: list[str] = Field(
        description="Short facts the surgeon needs that have no field of their own; see the instructions."
    )
    first_responder_surname: str
    first_responder_first_name: str
    first_responder_last4: str


SYSTEM_PROMPT = """\
You fill in TCCC casualty cards from recorded handovers. The card travels with the casualty and the \
surgeon acts on it, so a made-up detail is worse than a blank: record only what the handover says.

You get one or more machine transcripts of the SAME recording, made by different speech-to-text \
systems. The audio can be noisy, over a radio, or have two voices, so the transcripts contain mishearings \
and differ from each other. Read them together as one handover:
- Where they agree, that is what was said.
- Where they differ, take the reading that fits the rest of the handover (times in order, numbers that \
are medically possible, the military and medical vocabulary below) and say so in `disagreements`. A \
garbled word in one transcript is often clear in the other.
- Numbers may be spoken digit by digit ("one two six" = 126, "niner" = 9), times as "zero nine thirty" or \
"oh nine thirty" (0930; "zone"/"zero" are the same word misheard). Letters come in the phonetic \
alphabet ("Juliet Sierra" = JS).

How handovers work:
- They usually follow MIST: Mechanism, Injuries, Signs (vital signs), Treatment - not always in order.
- A speaker may correct themselves ("correction", "no, sorry", "ignore that"). The corrected version \
is the only one that counts, everywhere it applies; something said about another casualty does not count.
- The battle roster number is the casualty's ID: first-name initial, surname initial, last four digits \
of the service number. Fill `battle_roster` only when the handover gives a battle roster number, and \
`last4` only when it gives the last four on their own; never build one from the other.
- Evac category: urgent, priority or routine. "Cat A" and "T1" mean urgent, "Cat B"/"T2" priority, \
"Cat C"/"T3" routine. A CAT is also a tourniquet (Combat Application Tourniquet): "CAT on at ...", \
"Cat left leg at ..." is a tourniquet of type CAT, not a category.
- Ranks are not part of a name. The sender ("sent by", "this is", "treated by") is the first responder.
- Units are British regiments and battalions said in short form ("1 Yorks", "2 Lancs", "3 Para", "1 \
Rifles"). Speech-to-text often garbles them into ordinary words; when the transcripts' versions clearly \
sound like one real unit, write that unit and note it in `disagreements`.
- A time and a date said one after the other can run together in a transcript ("twenty forty three \
November" is 2040 on 3 November).
- Never work a time out. Record a time only when it is said as the time of that event; "about ten \
minutes ago" or "time now is ..." gives no time for anything.

What goes where:
- Mechanism: tick every one that applies; burn applies whenever the casualty was burned.
- Treatments and medications: only what was actually done or given. Something withheld, drawn up but \
not given, not available, or planned goes to `other_notes` instead (e.g. "fentanyl withheld (opioid \
allergy)").
- A fentanyl lozenge (lollipop) is fentanyl, route OTFC; "800" means 800 mcg. TXA is tranexamic acid. \
Celox, QuikClot or haemostatic gauze packed into a wound is a haemostatic dressing. A pelvic binder, \
collar or sling has no field: put it in `other_notes`.
- A tourniquet on a limb: one entry per tourniquet with the limb it is on. If the time is not known, \
leave it empty and add e.g. "TQ time unknown" to `other_notes`.
- Vital signs: one entry per set of observations. Write "pulse_site" only if radial or carotid is said \
for that pulse.
- Injuries: one entry per injured place, with the closest `body_part`. An amputation or wound "above \
the knee" is "leg above knee", "below the knee" is "leg below knee"; a limb named with no further detail \
is "whole leg" / "whole arm". "face" is the whole face; one side of the face is "cheek". Use side "both" \
for "both legs". Describe the injury at each place in the singular ("fragment wound"), as briefly as the \
handover does.
- `other_notes` holds, each as a short phrase in the handover's own words: circumstances of the \
mechanism ("pressure plate IED", "driver of Foxhound", "fall approx 3 m from vehicle"); findings with no \
field ("no radial pulse", "brief loss of consciousness", "burns approx 18% TBSA"); care with no field; \
anything the speaker says was withheld, not done, not known or not heard ("last four unknown", "BP not \
taken"). Keep it short: do not repeat what already has a field (mechanism, vital signs, treatments and \
drugs given, tourniquets), do not restate an injury, and do not list things the handover simply never \
mentioned - silence is not a note.

Formats: times as HHMM (24-hour, four digits); the date as DD-MON-YY; a value that was not said is "" \
(or an empty list). Each `quote` is copied exactly from one of the transcripts.
"""


def user_message(transcripts: dict[str, str]) -> str:
    parts = [
        f'<transcript system="{name}">\n{text.strip()}\n</transcript>' for name, text in transcripts.items()
    ]
    return "\n\n".join(parts) + "\n\nFill in the handover from these transcripts of one recording."


def request_body(transcripts: dict[str, str], model: str) -> dict:
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message(transcripts)},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "handover", "strict": True, "schema": Handover.model_json_schema()},
        },
        "provider": {"require_parameters": True},
    }


Post = Callable[[dict], str]


def openrouter_post(body: dict) -> str:
    """Send one chat request; return the text of the answer."""
    load_dotenv(ROOT / ".env")
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not set: put it into .env (see .env.example)")
    response = httpx.post(ENDPOINT, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=300)
    if response.status_code != 200:
        raise RuntimeError(f"extraction failed ({response.status_code}): {response.text[:500]}")
    answer = response.json()
    if "choices" not in answer:
        raise RuntimeError(f"extraction failed: {json.dumps(answer)[:500]}")
    return answer["choices"][0]["message"]["content"]


def extract(file: str, transcripts: dict[str, str], model: str, post: Post = openrouter_post) -> Handover:
    """The handover of one recording, from the cache or from the model."""
    body = request_body(transcripts, model)
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    cached = EXTRACTIONS_DIR / f"{Path(file).stem}.{digest}.json"
    if cached.exists():
        return Handover.model_validate_json(cached.read_text(encoding="utf-8"))
    handover = Handover.model_validate_json(post(body))
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_text(handover.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return handover


# ---------------------------------------------------------------------------------------------------
# Checks in code


def _words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def drop_unsupported(handover: Handover, transcripts: dict[str, str]) -> tuple[Handover, list[str]]:
    """Remove every injury, tourniquet, vitals set and medication whose quote is in no transcript."""
    # Padded with spaces so that a quote matches whole words only ("pulse 9" is not in "pulse 98").
    heard = [f" {_words(text)} " for text in transcripts.values()]
    dropped = []
    kept = {}
    for group in ("injuries", "tourniquets", "vitals", "medications"):
        kept[group] = []
        for item in getattr(handover, group):
            quote = _words(item.quote)
            if quote and any(f" {quote} " in text for text in heard):
                kept[group].append(item)
            else:
                dropped.append(f"{group}: dropped, its quote is in no transcript: {item.quote!r}")
    return handover.model_copy(update=kept), dropped


TIME = re.compile(r"([01]\d|2[0-3])[0-5]\d")
DATE = re.compile(r"(0[1-9]|[12]\d|3[01])-(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)-\d\d")
FORMATS = {
    "time": TIME,
    "date": DATE,
    "last4": re.compile(r"\d{4}"),
    "battle_roster": re.compile(r"[A-Z]{2}\d{4}"),
    "number": re.compile(r"\d{1,3}"),
}

AVPU_LABELS = {"A": "A - Alert", "V": "V - Verbal", "P": "P - Pain", "U": "U - Unresp"}
PAIN_LABELS = {
    "0": "0 None", "1": "1 Very Mild", "2": "2 Discomfort", "3": "3 Tolerable", "4": "4 Distressing",
    "5": "5 Very Distress", "6": "6 Intense", "7": "7 Very Intense", "8": "8 Horrible",
    "9": "9 Excruciating", "10": "10 Unimaginable",
}  # fmt: skip
MEDICATION_SLOTS = {"fluid": 2, "blood": 2, "analgesic": 3, "antibiotic": 2, "other": 2}
MEDICATION_PREFIX = {"other": "other_med"}
VITALS_COLUMNS = 4


def full_name(surname: str, first_name: str) -> str:
    return ", ".join(part.strip() for part in (surname, first_name) if part.strip())


def to_card(file: str, handover: Handover) -> tuple[Card, list[str]]:
    """Lay the handover out on the card. Returns the card and what had to be blanked or left over."""
    card = blank_card(file)
    problems: list[str] = []

    def put(key: str, value: str, kind: str | None = None) -> None:
        value = value.strip()
        if value and kind and not FORMATS[kind].fullmatch(value):
            problems.append(f"{key}: blanked, {value!r} is not a {kind}")
            return
        card[key] = value

    h = handover
    put("name", full_name(h.casualty_surname, h.casualty_first_name))
    put("last4", h.last4, "last4")
    put("battle_roster", h.battle_roster.upper(), "battle_roster")
    card["gender_m"], card["gender_f"] = h.gender == "M", h.gender == "F"
    put("service", h.service)
    put("unit", h.unit)
    put("allergies", h.allergies)
    put("date", h.date.upper(), "date")
    put("time", h.time_of_injury, "time")
    for category in ("urgent", "priority", "routine"):
        card[f"evac_{category}"] = h.evac == category
    for mechanism in h.mechanisms:
        card[f"mechanism_{mechanism}"] = True
    if "other" in h.mechanisms:
        put("mechanism_other_text", h.mechanism_other_text)

    left_over = []  # what the card has no row for; it goes to the notes so that nothing said is lost
    for tq in h.tourniquets:
        if tq.site in ("junctional", "truncal"):
            # The card has a tick box and a type for these, but no time: the time goes to the notes.
            card[f"tq_{tq.site}"] = True
            if not card["tq_type"]:
                put("tq_type", tq.type)
            if tq.time.strip():
                left_over.append(f"{tq.site} TQ at {tq.time.strip()}")
            continue
        card["tq_extremity"] = True
        # One row per limb on the card: a second tourniquet on the same limb only fills what is empty,
        # and a value that does not fit is reported instead of silently lost.
        for part, value, kind in (("type", tq.type, None), ("time", tq.time, "time")):
            key = f"tq_{tq.site}_{part}"
            if not card[key]:
                put(key, value, kind)
            elif value.strip() and value.strip() != card[key]:
                problems.append(
                    f"{key}: a second tourniquet on this limb says {value!r}, card keeps {card[key]!r}"
                )
                left_over.append(f"second TQ {tq.site.replace('_', ' ')}: {part} {value.strip()}")

    for column, signs in enumerate(h.vitals, start=1):
        if column > VITALS_COLUMNS:
            problems.append(f"vitals: the card has {VITALS_COLUMNS} columns, set {column} went to the notes")
            said = signs.model_dump(exclude={"quote"})
            left_over.append("obs " + ", ".join(f"{name} {value}" for name, value in said.items() if value))
            continue
        prefix = f"signs_{column}_"
        put(prefix + "time", signs.time, "time")
        put(prefix + "pulse", f"{signs.pulse_rate} {signs.pulse_site}" if signs.pulse_rate.strip() else "")
        put(prefix + "bp_systolic", signs.bp_systolic, "number")
        put(prefix + "bp_diastolic", signs.bp_diastolic, "number")
        put(prefix + "resp_rate", signs.resp_rate, "number")
        put(prefix + "spo2", signs.spo2, "number")
        card[prefix + "avpu"] = AVPU_LABELS.get(signs.avpu, "")
        card[prefix + "pain"] = PAIN_LABELS.get(signs.pain, "")

    for treatment in h.treatments:
        card[treatment] = True
    card["eye_shield"] = bool(card["eye_shield_right"] or card["eye_shield_left"])
    if card["dressing_other"]:
        put("dressing_type", h.dressing_other_type)
    if card["hypothermia_prevention"]:
        put("hypothermia_prevention_type", h.hypothermia_prevention_type)

    used = dict.fromkeys(MEDICATION_SLOTS, 0)
    for med in h.medications:
        if used[med.category] == MEDICATION_SLOTS[med.category]:
            left_over.append(" ".join(part for part in (med.name, med.dose, med.route, med.time) if part))
            continue
        used[med.category] += 1
        prefix = f"{MEDICATION_PREFIX.get(med.category, med.category)}_{used[med.category]}_"
        put(prefix + "name", med.name)
        put(prefix + ("dose" if prefix + "dose" in card else "volume"), med.dose)
        put(prefix + "route", med.route)
        put(prefix + "time", med.time, "time")

    injuries = "; ".join(f"{injury.location}: {injury.description}" for injury in h.injuries)
    notes = ([f"Injuries: {injuries}"] if injuries else []) + [note.strip() for note in h.other_notes]
    card["notes"] = "; ".join(notes + left_over)
    regions = set()
    for injury in h.injuries:
        found = regions_for(injury.body_part, injury.side)
        if not found and injury.body_part != "unknown":
            problems.append(f"body map: no side was said for {injury.location!r}, nothing ticked")
        regions.update(found)
    card["injury_boxes"] = sorted(regions)

    put("first_responder_name", full_name(h.first_responder_surname, h.first_responder_first_name))
    put("first_responder_last4", h.first_responder_last4, "last4")
    return card, problems
