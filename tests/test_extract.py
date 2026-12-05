import pytest

from scribe import extract
from scribe.bodymap import regions_for
from scribe.card import TRUTH_FILE
from scribe.extract import Handover, Injury, Medication, Tourniquet, Vitals, drop_unsupported, to_card

pytestmark = pytest.mark.skipif(not TRUTH_FILE.exists(), reason="the exercise data is not in data/")

TRANSCRIPT = (
    "Battle roster Juliet Sierra 4417, male. IED at 1420. Left leg gone below the knee. "
    "CAT left leg at 1422. Obs at 1428, radial pulse 128, BP 92 over 58, responds to voice, pain 9. "
    "Fentanyl lozenge 800 at 1430. Evac urgent."
)


def handover(**changes) -> Handover:
    values = dict(
        disagreements=[], casualty_surname="", casualty_first_name="", last4="", battle_roster="JS4417",
        gender="M", service="", unit="", allergies="", date="", time_of_injury="1420", evac="urgent",
        mechanisms=["ied"], mechanism_other_text="",
        injuries=[
            Injury(location="left leg below knee", description="traumatic amputation",
                   body_part="leg below knee", side="left", quote="Left leg gone below the knee")
        ],
        tourniquets=[Tourniquet(site="left_leg", type="CAT", time="1422", quote="CAT left leg at 1422")],
        vitals=[
            Vitals(time="1428", pulse_rate="128", pulse_site="radial", bp_systolic="92", bp_diastolic="58",
                   resp_rate="", spo2="", avpu="V", pain="9", quote="radial pulse 128, BP 92 over 58")
        ],
        treatments=["hypothermia_prevention"], dressing_other_type="",
        hypothermia_prevention_type="blizzard blanket",
        medications=[Medication(category="analgesic", name="fentanyl", dose="800 mcg", route="OTFC",
                                time="1430", quote="Fentanyl lozenge 800 at 1430")],
        other_notes=["dismounted"],
        first_responder_surname="Jones", first_responder_first_name="Sam", first_responder_last4="3318",
    )  # fmt: skip
    return Handover(**(values | changes))


def filled(card) -> dict:
    return {key: value for key, value in card.items() if value and key != "file"}


def test_handover_is_laid_out_on_the_card():
    card, problems = to_card("handover-abc.wav", handover())
    assert problems == []
    assert filled(card) == {
        "battle_roster": "JS4417", "gender_m": True, "time": "1420", "evac_urgent": True,
        "mechanism_ied": True, "tq_left_leg_type": "CAT", "tq_left_leg_time": "1422", "tq_extremity": True,
        "signs_1_time": "1428", "signs_1_pulse": "128 radial", "signs_1_bp_systolic": "92",
        "signs_1_bp_diastolic": "58", "signs_1_avpu": "V - Verbal", "signs_1_pain": "9 Excruciating",
        "analgesic_1_name": "fentanyl", "analgesic_1_dose": "800 mcg", "analgesic_1_route": "OTFC",
        "analgesic_1_time": "1430", "hypothermia_prevention": True,
        "hypothermia_prevention_type": "blizzard blanket",
        "notes": "Injuries: left leg below knee: traumatic amputation; dismounted",
        "first_responder_name": "Jones, Sam", "first_responder_last4": "3318",
        "injury_boxes": ["Ant_Left_Proximal_Lateral_Lower_Leg", "Ant_Left_Proximal_Medial_Lower_Leg"],
    }  # fmt: skip


def test_a_value_in_the_wrong_format_is_blanked_and_reported():
    card, problems = to_card(
        "handover-abc.wav", handover(time_of_injury="about two", first_responder_last4="266L")
    )
    assert card["time"] == "" and card["first_responder_last4"] == ""
    assert len(problems) == 2


def test_second_tourniquet_on_a_limb_fills_only_what_is_empty():
    first = Tourniquet(site="right_leg", type="CAT", time="", quote="q")
    second = Tourniquet(site="right_leg", type="", time="1235", quote="q")
    card, _ = to_card("handover-abc.wav", handover(tourniquets=[first, second]))
    assert (card["tq_right_leg_type"], card["tq_right_leg_time"]) == ("CAT", "1235")


def test_medication_beyond_the_cards_rows_goes_to_notes():
    txa = Medication(category="other", name="TXA", dose="1 g", route="IV", time="0900", quote="q")
    card, _ = to_card("handover-abc.wav", handover(medications=[txa, txa, txa]))
    assert card["other_med_2_name"] == "TXA"
    assert card["notes"].endswith("TXA 1 g IV 0900")


def test_item_whose_quote_is_in_no_transcript_is_dropped():
    made_up = Medication(category="analgesic", name="morphine", dose="10 mg", route="IV", time="1500",
                         quote="morphine 10 milligrams IV at 1500")  # fmt: skip
    given = handover().medications[0]
    kept, dropped = drop_unsupported(handover(medications=[given, made_up]), {"a": "static", "b": TRANSCRIPT})
    assert kept.medications == [given]
    assert len(kept.injuries) == len(kept.tourniquets) == len(kept.vitals) == 1
    assert len(dropped) == 1 and "morphine" in dropped[0]


def test_model_answer_is_cached_by_what_was_sent(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "EXTRACTIONS_DIR", tmp_path)
    calls = []

    def fake_model(body):
        calls.append(body)
        return handover().model_dump_json()

    extract.extract("handover-abc.wav", {"a": TRANSCRIPT}, "some/model", fake_model)
    extract.extract("handover-abc.wav", {"a": TRANSCRIPT}, "some/model", fake_model)
    assert len(calls) == 1
    extract.extract("handover-abc.wav", {"a": TRANSCRIPT + " Over."}, "some/model", fake_model)
    assert len(calls) == 2
    assert calls[0]["response_format"]["json_schema"]["strict"] is True
    assert TRANSCRIPT in calls[0]["messages"][1]["content"]


@pytest.mark.parametrize(
    ("part", "side", "expected"),
    [
        ("thigh", "right", ["Ant_Right_Middle_Lateral_Thigh", "Ant_Right_Middle_Medial_Thigh"]),
        ("lower abdomen", "left", ["LLQ"]),
        ("abdomen", "none", ["LUQ", "RUQ", "LLQ", "RLQ"]),
        ("pelvis", "none", ["Pelvis"]),
        ("groin", "both", ["Left_Groin", "Right_Groin"]),
        ("unknown", "left", []),
    ],
)
def test_body_part_becomes_regions(part, side, expected):
    assert regions_for(part, side) == expected


def test_every_body_part_maps_to_real_regions():
    from scribe.bodymap import REGIONS

    for part in REGIONS:
        for side in ("left", "right", "both", "none"):
            regions_for(part, side)


def test_junctional_tourniquet_keeps_its_time_in_the_notes():
    junctional = Tourniquet(site="junctional", type="SAM", time="0748", quote="q")
    card, _ = to_card("handover-abc.wav", handover(tourniquets=[junctional]))
    assert card["tq_junctional"] is True and card["tq_extremity"] is False
    assert "junctional TQ at 0748" in card["notes"]


def test_second_tourniquet_with_a_different_time_is_reported_not_merged_silently():
    first = Tourniquet(site="left_leg", type="", time="1010", quote="q")
    second = Tourniquet(site="left_leg", type="CAT", time="1022", quote="q")
    card, problems = to_card("handover-abc.wav", handover(tourniquets=[first, second]))
    assert card["tq_left_leg_time"] == "1010"
    assert any("1022" in problem for problem in problems)
    assert "second TQ left leg: time 1022" in card["notes"]


def test_quote_must_match_whole_words():
    partial = handover().vitals[0].model_copy(update={"quote": "radial pulse 12"})
    kept, dropped = drop_unsupported(handover(vitals=[partial]), {"a": TRANSCRIPT})
    assert kept.vitals == [] and len(dropped) == 1


def test_limb_with_no_side_ticks_nothing_and_is_reported():
    unsided = handover().injuries[0].model_copy(update={"body_part": "thigh", "side": "none"})
    card, problems = to_card("handover-abc.wav", handover(injuries=[unsided]))
    assert card["injury_boxes"] == []
    assert any("no side" in problem for problem in problems)


def test_fifth_set_of_vital_signs_goes_to_the_notes():
    signs = handover().vitals[0]
    fifth = signs.model_copy(update={"time": "1500", "pulse_rate": "88"})
    card, problems = to_card("handover-abc.wav", handover(vitals=[signs] * 4 + [fifth]))
    assert "time 1500, pulse_rate 88" in card["notes"]
    assert len(problems) == 1
