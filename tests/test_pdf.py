import pytest

from scribe.card import DATA_DIR, TRUTH_FILE, load_truth
from scribe.pdf import fill_pdf, read_pdf

pytestmark = pytest.mark.skipif(not TRUTH_FILE.exists(), reason="the exercise data is not in data/")


def _unwrapped(values):
    """The golden cards break long notes into lines by hand; the words are what must match."""
    return {name: " ".join(v.split()) if isinstance(v, str) else v for name, v in values.items()}


def test_truth_filled_into_the_form_equals_every_golden_card(tmp_path):
    """Filling the ground truth through our code must reproduce the supplied golden PDFs, field by field."""
    for file, card in load_truth().items():
        stem = file.removesuffix(".wav")
        ours = tmp_path / f"{stem}.pdf"
        fill_pdf(card, ours)
        golden = read_pdf(DATA_DIR / "golden-cards" / f"{stem}.pdf")
        assert _unwrapped(read_pdf(ours)) == _unwrapped(golden), file


def test_unknown_region_is_an_error(tmp_path):
    card = dict(load_truth()["handover-aim.wav"], injury_boxes=["Left_Wing"])
    with pytest.raises(KeyError):
        fill_pdf(card, tmp_path / "card.pdf")
