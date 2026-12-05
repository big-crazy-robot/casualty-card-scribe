"""Command line: ``uv run python -m scribe <step>``."""

import argparse
import json
from pathlib import Path

from scribe import extract, pdf, score, transcribe
from scribe.card import OUTPUT_DIR, load_cards, load_truth, save_card

CARDS_DIR = OUTPUT_DIR / "cards"
PDF_DIR = OUTPUT_DIR / "pdf"
SCORE_FILE = OUTPUT_DIR / "score.json"
REVIEW_DIR = OUTPUT_DIR / "review"
DEFAULT_STT_MODEL = "elevenlabs/scribe-v2"
# All three are sent to the extraction model: each hears details the others miss on noisy audio.
STT_MODELS = ["elevenlabs/scribe-v2", "openai/gpt-transcribe", "assemblyai/universal-3-6-pro"]


def extract_all(names: list[str], tune_only: bool, model: str) -> None:
    """Transcripts -> card JSON, plus a review file listing what a medic should double-check."""
    recordings = transcribe.recordings(names)
    if tune_only:
        tune, _ = score.tune_and_held_out(list(load_truth()))
        recordings = [recording for recording in recordings if recording.name in tune]
    for recording in recordings:
        transcripts = {stt: transcribe.transcribe(recording, stt) for stt in STT_MODELS}
        handover = extract.extract(recording.name, transcripts, model)
        handover, dropped = extract.drop_unsupported(handover, transcripts)
        card, problems = extract.to_card(recording.name, handover)
        save_card(card, CARDS_DIR)
        review = {
            "warnings": transcribe.speech_warnings(recording, transcripts),
            "disagreements": handover.disagreements,
            "dropped": dropped,
            "problems": problems,
        }
        REVIEW_DIR.mkdir(parents=True, exist_ok=True)
        review_file = REVIEW_DIR / f"{recording.stem}.json"
        review_file.write_text(json.dumps(review, indent=2) + "\n", encoding="utf-8")
        flags = len(dropped) + len(problems)
        for warning in review["warnings"]:
            print(f"{recording.name}: WARNING {warning}")
        print(f"{recording.name}: card written" + (f", {flags} value(s) removed by checks" if flags else ""))


def fill_all(cards_dir: Path) -> None:
    cards = load_cards(cards_dir)
    for file, card in cards.items():
        pdf.fill_pdf(card, PDF_DIR / (Path(file).stem + ".pdf"))
    print(f"filled {len(cards)} PDF cards in {PDF_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="scribe", description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)
    for name, text in (
        ("fill", "fill the PDF form from every card"),
        ("score", "compare the cards with the ground truth"),
    ):
        step = steps.add_parser(name, help=text)
        step.add_argument("--cards", type=Path, default=CARDS_DIR, help="folder with the card JSON files")
    step = steps.add_parser("transcribe", help="speech to text for the recordings (cached)")
    step.add_argument("--model", default=DEFAULT_STT_MODEL, choices=sorted(transcribe.MODELS))
    step.add_argument("files", nargs="*", help="recordings to do, e.g. aim bwt; all when omitted")
    step = steps.add_parser("extract", help="transcripts to card JSON (cached)")
    step.add_argument("--model", default=extract.DEFAULT_MODEL)
    step.add_argument("--tune", action="store_true", help="only the 15 recordings used for tuning")
    step.add_argument("files", nargs="*", help="recordings to do, e.g. aim bwt; all when omitted")
    args = parser.parse_args()

    if args.step == "transcribe":
        transcribe.run(args.model, args.files)
    elif args.step == "extract":
        extract_all(args.files, args.tune, args.model)
    elif args.step == "fill":
        fill_all(args.cards)
    elif args.step == "score":
        score.run(args.cards, SCORE_FILE)


if __name__ == "__main__":
    main()
