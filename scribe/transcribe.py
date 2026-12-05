"""Speech to text through OpenRouter's transcription endpoint, cached on disk.

One transcript per recording and model: ``output/transcripts/<model>/<recording>.txt``. A recording that
already has a transcript is never sent again.
"""

import base64
import os
import wave
from collections.abc import Callable
from pathlib import Path

import httpx
from dotenv import load_dotenv

from scribe.card import DATA_DIR, OUTPUT_DIR, ROOT

RECORDINGS_DIR = DATA_DIR / "recordings"
TRANSCRIPTS_DIR = OUTPUT_DIR / "transcripts"
ENDPOINT = "https://openrouter.ai/api/v1/audio/transcriptions"

# General vocabulary of a casualty handover, to bias recognition on noisy audio: terms of the brief
# and the printed card, plus drug and kit names seen while exploring the data. Some of those were seen
# in the ground truth of held-out recordings (e.g. "SOFTT-W", "moxifloxacin") - see README, "Rough edges".
KEYTERMS = [
    "MIST", "battle roster", "last four", "Cat A", "Cat B", "Cat C", "T1", "T2", "T3",
    "urgent", "priority", "routine", "GSW", "IED", "RPG", "MVC", "tourniquet", "CAT tourniquet",
    "SOFTT-W", "junctional", "haemostatic", "pressure dressing", "chest seal", "needle decompression",
    "NPA", "cric", "AVPU", "radial", "carotid", "sats", "TXA", "fentanyl", "OTFC", "lozenge",
    "ketamine", "morphine", "ertapenem", "moxifloxacin", "Hartmann's", "Plasma-Lyte", "whole blood",
    "freeze-dried plasma", "IV", "IO", "IM", "pill pack", "splint", "eye shield", "blizzard blanket",
    "NKDA",
]  # fmt: skip

# Models tried in the bake-off; the flag says whether the model accepts the vocabulary hint
# (https://openrouter.ai/api/v1/audio/transcriptions/models, read on 05.12.2026).
MODELS = {
    "elevenlabs/scribe-v2": True,
    "openai/gpt-transcribe": True,
    "openai/whisper-large-v3": False,
    "assemblyai/universal-3-6-pro": True,
    "google/gemini-3.5-transcribe": True,
}

Post = Callable[[dict], dict]


def api_key() -> str:
    load_dotenv(ROOT / ".env")
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("OPENROUTER_API_KEY is not set: put it into .env (see .env.example)")
    return key


def openrouter_post(body: dict) -> dict:
    response = httpx.post(ENDPOINT, json=body, headers={"Authorization": f"Bearer {api_key()}"}, timeout=120)
    if response.status_code != 200:
        raise RuntimeError(f"transcription failed ({response.status_code}): {response.text[:500]}")
    return response.json()


def transcript_path(recording: Path, model: str) -> Path:
    return TRANSCRIPTS_DIR / model.replace("/", "--") / (recording.stem + ".txt")


def transcribe(recording: Path, model: str, post: Post = openrouter_post) -> str:
    """The transcript of one recording, from the cache or from the model."""
    cached = transcript_path(recording, model)
    if cached.exists():
        return cached.read_text(encoding="utf-8")
    body = {
        "model": model,
        "language": "en",
        "input_audio": {"data": base64.b64encode(recording.read_bytes()).decode("ascii"), "format": "wav"},
    }
    if MODELS[model]:
        body["keyterms"] = KEYTERMS
    text = post(body)["text"].strip()
    if not text:
        raise RuntimeError(f"{model} returned an empty transcript for {recording.name}")
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_text(text + "\n", encoding="utf-8")
    return text


# Handovers are spoken at two to three words a second; far fewer means most of the audio was lost.
MIN_WORDS_PER_SECOND = 1.0


def speech_warnings(recording: Path, transcripts: dict[str, str]) -> list[str]:
    """Say so when even the fullest transcript is far shorter than the recording."""
    with wave.open(str(recording)) as audio:
        seconds = audio.getnframes() / audio.getframerate()
    words = max(len(text.split()) for text in transcripts.values())
    if words / seconds < MIN_WORDS_PER_SECOND:
        return [
            f"only {words} words recognised in {seconds:.0f} s of audio: most of this handover was not "
            "heard, the card is incomplete - a person must listen to the recording"
        ]
    return []


def recordings(names: list[str] | None = None) -> list[Path]:
    """All recordings, or the named ones (``aim`` or ``handover-aim.wav``)."""
    if not names:
        return sorted(RECORDINGS_DIR.glob("*.wav"))
    stems = [Path(name).stem for name in names]
    return [
        RECORDINGS_DIR / f"{stem if stem.startswith('handover-') else 'handover-' + stem}.wav"
        for stem in stems
    ]


def run(model: str, names: list[str] | None = None) -> None:
    for recording in recordings(names):
        text = transcribe(recording, model)
        print(f"--- {recording.name} [{model}]\n{text}\n")
