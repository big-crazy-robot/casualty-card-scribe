"""Body part -> regions of the card's body map.

The model names the injured part from the closed list below and its side; this table turns that into the
form's checkboxes. ``{S}`` stands for ``Left`` or ``Right``. Parts without ``{S}`` have no side.
"""

from typing import Literal, get_args

from scribe.card import region_names

BodyPart = Literal[
    "forehead", "scalp", "back of head", "face", "cheek", "eye", "ear", "nose", "mouth", "chin",
    "neck", "back of neck",
    "shoulder", "collarbone", "armpit", "upper arm", "elbow", "forearm", "wrist", "hand", "fingers",
    "thumb", "whole arm",
    "chest", "upper chest", "lower chest", "sternum",
    "abdomen", "upper abdomen", "lower abdomen", "flank", "pelvis", "groin", "genitals", "hip",
    "back", "upper back", "shoulder blade", "middle back", "lower back", "spine", "buttock",
    "thigh", "leg above knee", "knee", "leg below knee", "lower leg", "calf", "ankle", "foot", "heel",
    "toes", "whole leg",
    "unknown",
]  # fmt: skip
Side = Literal["left", "right", "both", "none"]

REGIONS: dict[str, list[str]] = {
    "forehead": ["AnteriorHead"],
    "scalp": ["AnteriorHead", "PosteriorHead"],
    "back of head": ["PosteriorHead"],
    "face": ["Chin", "Left_Cheek", "Right_Cheek", "Mouth", "Nose"],
    "cheek": ["{S}_Cheek"],
    "eye": ["{S}_Eye"],
    "ear": ["{S}_Ear"],
    "nose": ["Nose"],
    "mouth": ["Mouth"],
    "chin": ["Chin"],
    "neck": ["AnteriorNeck"],
    "back of neck": ["PosteriorNeck"],
    "shoulder": ["Ant_{S}_Shoulder"],
    "collarbone": ["{S}_Upper_Chest"],
    "armpit": ["{S}_Axillary"],
    "upper arm": ["Ant_{S}_Lateral_Bicep", "Ant_{S}_Medial_Bicep"],
    "elbow": ["Ant_{S}_Elbow"],
    "forearm": ["Ant_{S}_Middle_Lateral_Forearm", "Ant_{S}_Middle_Medial_Forearm"],
    "wrist": ["Ant_{S}_Wrist"],
    "hand": ["{S}_Palm"],
    "fingers": ["Ant_{S}_Fingers"],
    "thumb": ["Ant_{S}_Thumb"],
    "whole arm": [
        "Ant_{S}_Lateral_Bicep",
        "Ant_{S}_Medial_Bicep",
        "Ant_{S}_Elbow",
        "Ant_{S}_Middle_Lateral_Forearm",
        "Ant_{S}_Middle_Medial_Forearm",
    ],  # fmt: skip
    "chest": ["{S}_Upper_Chest", "{S}_Lower_Chest"],
    "upper chest": ["{S}_Upper_Chest"],
    "lower chest": ["{S}_Lower_Chest"],
    "sternum": ["Sternum"],
    "abdomen": ["{S}UQ", "{S}LQ"],
    "upper abdomen": ["{S}UQ"],
    "lower abdomen": ["{S}LQ"],
    "flank": ["{S}_Flank"],
    "pelvis": ["Pelvis"],
    "groin": ["{S}_Groin"],
    "genitals": ["Genitals"],
    "hip": ["{S}_Hip"],
    "back": ["{S}_Upper_Back", "{S}_Middle_Back", "{S}_Lower_Back"],
    "upper back": ["{S}_Upper_Back"],
    "shoulder blade": ["{S}_Upper_Back"],
    "middle back": ["{S}_Middle_Back"],
    "lower back": ["{S}_Lower_Back"],
    "spine": ["Thoracic_Spine", "Lumbar_Spine"],
    "buttock": ["{S}_Buttock"],
    "thigh": ["Ant_{S}_Middle_Lateral_Thigh", "Ant_{S}_Middle_Medial_Thigh"],
    "leg above knee": ["Ant_{S}_Distal_Lateral_Thigh", "Ant_{S}_Distal_Medial_Thigh"],
    "knee": ["Ant_{S}_Knee"],
    "leg below knee": ["Ant_{S}_Proximal_Lateral_Lower_Leg", "Ant_{S}_Proximal_Medial_Lower_Leg"],
    "lower leg": ["Ant_{S}_Middle_Lateral_Lower_Leg", "Ant_{S}_Middle_Medial_Lower_Leg"],
    "calf": ["Post_{S}_Middle_Lateral_Lower_Leg", "Post_{S}_Middle_Medial_Lower_Leg"],
    "ankle": ["Ant_{S}_Ankle"],
    "foot": ["Ant_{S}_Foot"],
    "heel": ["{S}_Heel"],
    "toes": ["Ant_{S}_Big_Toe", "Ant_{S}_Other_Toes"],
    "whole leg": [
        "Ant_{S}_Middle_Lateral_Thigh",
        "Ant_{S}_Middle_Medial_Thigh",
        "Ant_{S}_Knee",
        "Ant_{S}_Middle_Lateral_Lower_Leg",
        "Ant_{S}_Middle_Medial_Lower_Leg",
    ],  # fmt: skip
    "unknown": [],
}

assert set(REGIONS) == set(get_args(BodyPart)), "every body part needs its regions"


# Parts that span the midline: with no side said, the whole part is meant. Every other sided part
# (a limb, an eye, a hip) needs a side - without one nothing is ticked, because ticking both would put
# an injury on the uninjured side.
WHOLE_WHEN_UNSIDED = {
    "chest", "upper chest", "lower chest", "abdomen", "upper abdomen", "lower abdomen", "groin",
    "back", "upper back", "middle back", "lower back",
}  # fmt: skip


def regions_for(part: str, side: str) -> list[str]:
    """The body-map regions of one injured part; side is left, right, both or none."""
    sided = any("{S}" in template for template in REGIONS[part])
    if sided and side == "none" and part not in WHOLE_WHEN_UNSIDED:
        return []
    sides = {"left": ["Left"], "right": ["Right"]}.get(side, ["Left", "Right"])
    found = []
    for template in REGIONS[part]:
        if "{S}" not in template:
            found.append(template)
        elif template.startswith("{S}") and template[3:] in ("UQ", "LQ"):
            found += [s[0] + template[3:] for s in sides]  # abdominal quadrants: LUQ, RLQ, ...
        else:
            found += [template.replace("{S}", s) for s in sides]
    unknown = set(found) - set(region_names())
    if unknown:
        raise KeyError(f"not regions of the card's body map: {sorted(unknown)}")
    return found
