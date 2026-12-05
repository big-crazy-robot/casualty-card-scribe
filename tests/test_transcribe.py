import pytest

from scribe import transcribe as stt


@pytest.fixture
def recording(tmp_path, monkeypatch):
    monkeypatch.setattr(stt, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    path = tmp_path / "handover-abc.wav"
    path.write_bytes(b"RIFF fake audio")
    return path


def test_transcript_is_cached_and_the_model_is_asked_once(recording):
    calls = []

    def fake_post(body):
        calls.append(body)
        return {"text": " Casualty one, GSW right thigh. "}

    first = stt.transcribe(recording, "elevenlabs/scribe-v2", fake_post)
    second = stt.transcribe(recording, "elevenlabs/scribe-v2", fake_post)

    assert first.strip() == second.strip() == "Casualty one, GSW right thigh."
    assert len(calls) == 1
    assert calls[0]["input_audio"] == {"data": "UklGRiBmYWtlIGF1ZGlv", "format": "wav"}
    assert calls[0]["keyterms"] == stt.KEYTERMS


def test_vocabulary_hint_is_not_sent_to_a_model_that_rejects_it(recording):
    bodies = []
    stt.transcribe(recording, "openai/whisper-large-v3", lambda body: bodies.append(body) or {"text": "ok"})
    assert "keyterms" not in bodies[0]


def test_each_model_keeps_its_own_transcript(recording):
    stt.transcribe(recording, "elevenlabs/scribe-v2", lambda body: {"text": "one"})
    assert stt.transcribe(recording, "openai/gpt-transcribe", lambda body: {"text": "two"}) == "two"


def test_empty_transcript_is_an_error_and_is_not_cached(recording):
    with pytest.raises(RuntimeError):
        stt.transcribe(recording, "elevenlabs/scribe-v2", lambda body: {"text": "  "})
    assert not stt.transcript_path(recording, "elevenlabs/scribe-v2").exists()
