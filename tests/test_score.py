import pytest

from scribe.card import TRUTH_FILE, blank_card, load_truth
from scribe.score import group_of, notes_similarity, outcome, score_set, tune_and_held_out

needs_data = pytest.mark.skipif(not TRUTH_FILE.exists(), reason="the exercise data is not in data/")


@pytest.mark.parametrize(
    ("truth", "got", "expected"),
    [
        ("98 radial", "98 Radial", "correct"),
        ("Kaur, Jas", "Kaur,  Jas ", "correct"),
        ("98 radial", "98", "wrong"),
        ("2040", "", "missed"),
        ("", "2040", "invented"),
        ("", "", "blank"),
        (True, True, "correct"),
        (True, False, "missed"),
        (False, True, "invented"),
        (False, False, "blank"),
    ],
)
def test_outcome(truth, got, expected):
    assert outcome(truth, got) == expected


def test_notes_similarity_is_loose_but_not_blind():
    assert notes_similarity("Injuries: right thigh: GSW", "injuries: right thigh:  gsw") == 1.0
    assert notes_similarity("Injuries: right thigh: GSW", "") == 0.0


@needs_data
def test_every_field_has_a_group():
    for key in load_truth()["handover-aim.wav"]:
        if key not in ("file", "notes", "injury_boxes"):
            group_of(key)


@needs_data
def test_truth_against_itself_is_perfect():
    truth = load_truth()
    result = score_set(truth, truth, sorted(truth))
    assert result["fields"]["recall"] == 1.0
    assert result["fields"]["invented"] == 0
    assert result["body_map"]["exact_cards"] == 50
    assert result["notes"]["mean_similarity"] == 1.0
    assert result["errors"] == []


@needs_data
def test_no_cards_scores_zero_recall_and_nothing_invented():
    truth = load_truth()
    result = score_set(truth, {}, sorted(truth))
    assert result["fields"]["recall"] == 0.0
    assert result["fields"]["invented"] == 0
    assert result["fields"]["missed"] == result["fields"]["stated"] > 1000


@needs_data
def test_one_invented_and_one_wrong_value_are_counted():
    truth = load_truth()
    file = "handover-aim.wav"
    card = dict(truth[file], battle_roster="XX0000", time="2041", injury_boxes=["Pelvis"])
    result = score_set(truth, {file: card}, [file])
    assert result["fields"]["invented"] == 1
    assert result["fields"]["wrong"] == 1
    assert result["body_map"] == {
        "recall": 0.0, "precision": 0.0, "exact_cards": 0, "correct": 0, "missed": 2, "invented": 1
    }  # fmt: skip


@needs_data
def test_split_is_fifteen_and_thirty_five():
    tune, held_out = tune_and_held_out(list(load_truth()))
    assert (len(tune), len(held_out)) == (15, 35)
    assert not set(tune) & set(held_out)


@needs_data
def test_blank_card_has_the_truth_shape():
    truth = load_truth()["handover-aim.wav"]
    blank = blank_card("handover-aim.wav")
    assert blank.keys() == truth.keys()
    assert all(type(blank[key]) is type(truth[key]) for key in truth)
