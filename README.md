# Casualty Card Scribe

Turns a recorded casualty handover into a filled TCCC card. All 50 recordings of the exercise were
processed; the filled cards are in [`output/pdf/`](output/pdf) (and as data in
[`output/cards/`](output/cards)).

## The result in one minute

| | All 50 | The 35 never used for tuning |
| --- | --- | --- |
| **Of the values a handover gave, how many the card has exactly right** | **93.9%** (997 of 1,062) | **92.9%** |
| Of the values the card holds, how many are right | 95.4% | 94.5% |
| Values written that the handover never gave ("invented") | 16 | 14 |
| Values heard wrongly (a different value than the truth) | 32 | 24 |
| Values left blank although the handover gave them | 33 | 26 |
| Body map: injured regions found / ticked regions that are right | 84.7% / 95.4% | 80.3% / 94.4% |
| Plain accuracy over every field of the form, blanks included | 98.8% | 98.7% |

The headline is the first row, not the last. A card has 138 fields and a handover fills about 21 of them,
so **an empty card already scores 84.5% on plain accuracy** - that number flatters any system. What
matters to the surgeon is: of what was said, how much arrived intact, and did anything arrive that was
never said.

Cost: $2.78 of the $10 key for everything, experiments included; one card costs about 3 cents and
takes a few seconds.

## How it works

```
recording --> three transcripts --> one model call --> checks and layout in code --> card (JSON) --> PDF
              (three different        "what was said",   formats, the form's labels,
               speech-to-text         in a strict        body-map table, nothing
               systems)               structure          guessed
```

1. **Three listeners, not one.** Each recording is transcribed by three different speech-to-text
   systems (ElevenLabs Scribe v2, OpenAI GPT-Transcribe, AssemblyAI Universal 3.6). On clean audio they
   agree. On noisy audio each mishears different things - one hears "BP 90 over 58", two hear "92 over
   58" - and the disagreement itself is the signal that a value is shaky.
2. **One reading step.** A language model (Claude Sonnet 5.5) reads the three transcripts together and
   writes down what the handover said in a fixed structure: who, mechanism, injuries, tourniquets, each
   set of vital signs, each drug. It is told that a blank is better than a guess, to apply spoken
   corrections ("correction, it's the right knee"), and never to work a time out. Where the transcripts
   differ it must say which reading it took and why - that list is saved per card in
   [`output/review/`](output/review) as the things a medic should double-check.
3. **Everything else is ordinary code.** Which row of the card a drug goes in, the form's own labels
   ("V - Verbal", "9 Excruciating"), value formats, and a fixed table from body part to the regions of
   the body map. A value in an impossible format is blanked and reported (this caught a "last four" heard
   as "362L"). If almost nothing was recognised in a recording, the card carries a loud warning instead
   of looking finished.

Every step saves its result, so nothing is paid for twice: re-running the whole thing costs nothing
unless a transcript, the prompt or the model changes.

## Decisions, and why

- **Speech-to-text chosen by trying it.** I compared candidates on the six hardest recordings of the
  tuning set. Whisper collapsed on the noisiest one. Google's transcription model produced fluent text
  that was partly made up (it "heard" a different drug and a blanket nobody mentioned) - dangerous here,
  so it is out. No single system was best on every file, which is why the answer is three cheap ones
  together rather than one "best" one. Going from two to three transcripts did not raise the headline
  number but halved the wrong values on the tuning set: the model leaves a blank when three listeners
  disagree.
- **A single model call, not an agent.** The task is reading, not acting. One call with a strict
  structure is easy to test, cache and explain. The judgement that must not be left to a model (formats,
  slots, labels, the body map) is in code where it can be unit-tested.
- **Blank over guess, everywhere.** The model is told so, times are never calculated ("about ten minutes
  ago" gives no time), and things that were withheld or unknown go to the notes ("fentanyl withheld",
  "TQ time unknown") exactly as the supplied ground truth does.
- **Measurement that tries to be honest.** I had the answers for all 50 recordings, so the risk was
  tuning the system to the answer sheet. The prompt was iterated against the errors of 15 recordings only
  (the first 15 by file name); the other 35 were scored once, at the end, and nothing was changed to
  improve them afterwards. Their score is 3 points lower than the tuned 15 (92.9% vs 95.8%), which is the
  more believable number. The split is not airtight - see "Rough edges".
- **The data stays out of the repository.** The recordings and ground truth were given for this exercise;
  put them into `data/` to run it. The transcripts and cards we produced are included.

## How the accuracy is calculated

`uv run python -m scribe score` compares each card with `data/output-true-values.json`, field by field
(text ignoring case and spacing, otherwise exact). Each of the 137 fields of each card falls into one
case: **correct**, **wrong** (a different value), **missed** (blank, but the handover gave it),
**invented** (filled, but the handover did not give it) or blank on both sides.

- headline = correct / (correct + wrong + missed);
- "how much of what the card holds is right" = correct / (correct + wrong + invented);
- the free-text notes field is left out of these numbers, because two correct notes are rarely
  letter-for-letter equal; it is scored by text similarity instead (76.2% on average);
- the body map is scored by regions: found / should have been found, and right / ticked.

The full breakdown per group of fields and every single error are in
[`output/score.json`](output/score.json).

## Where it fails

- **Audio nobody can hear.** One recording (`kdb`) is 37 seconds of heavy rain; all three systems caught
  17 words. The card is nearly empty and says so. This one card is almost half of all missed values
  (15 of 33).
- **Single digits and names on noisy audio.** "0750" for "0755", "Reese" for "Reece", "Lead" for "Reid".
  Most of the 32 wrong values are of this kind, concentrated in times and in the sender's name. Nothing
  in a transcript says a digit was misheard; the review list catches it only when the listeners disagree.
- **Invented values (16).** I read each one. Four are a drug the handover states in plain words
  ("2 grams of TXA IV at 10:58", `roo`) that the answer sheet does not have - I believe the card is right
  there. Four are judgement calls on mechanism (burns ticked as a burn mechanism, a vehicle accident
  where the truth says blunt). The rest are small: "pressure held" read as a pressure dressing, "leg dressed"
  written as an other dressing (two fields), a service written where the truth has none (twice), the type
  of a junctional tourniquet written in the type box, and two real misreadings (a tourniquet time taken
  as the time of the observations; a pill pack heard in noise). None is an invented drug dose or an
  invented tourniquet.
- **Body map.** The table from body part to regions is hand-written, and it misses conventions of the
  answer sheet that it does not encode (front of chest includes the sternum; "foot to mid-shin").
- **The answer sheet itself is not perfect.** For example one card ticks the left hip where the handover
  and its own notes say right hip, another ticks a chest seal in a 7-second handover that never mentions
  one. So 100% is not reachable, and I did not bend the system towards such cases.

## What I would do next

1. **A confirmation screen for the medic**: the card with shaky values highlighted (the review list
   already exists) and a tap to play the few seconds of audio behind each one. The system should save
   writing time, not replace the last look.
2. **Listen to the audio directly for the worst recordings** - a model that takes audio, used only when
   the transcripts are thin or disagree, with the same blank-over-guess rule.
3. **Run it several times** to measure how much the score moves between identical runs; here each
   recording was read once, so the numbers carry a point or so of noise.
4. **Offline.** A field unit has no network: local speech-to-text and a small local model, measured with
   this same scoring script.
5. More recordings, so that the tuning set and the test set are both large enough to trust.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and Python 3.14. Put the exercise files into `data/` and the
OpenRouter key into `.env` (see `.env.example`).

```bash
uv sync
uv run python -m scribe transcribe --model elevenlabs/scribe-v2          # once per speech-to-text system
uv run python -m scribe transcribe --model openai/gpt-transcribe
uv run python -m scribe transcribe --model assemblyai/universal-3-6-pro
uv run python -m scribe extract      # transcripts -> output/cards/*.json and output/review/*.json
uv run python -m scribe fill         # cards -> output/pdf/*.pdf
uv run python -m scribe score        # the table above, and output/score.json
uv run pytest                        # 41 tests, no network (26 of them need data/ and are skipped without it)
```

With the included `output/` folder the first four commands answer from the saved results and cost
nothing.

| Where | What |
| --- | --- |
| `scribe/transcribe.py` | speech to text, saved per recording and system |
| `scribe/extract.py` | the prompt, the structure the model fills, the checks, the layout onto the card |
| `scribe/bodymap.py` | body part -> regions of the body map |
| `scribe/pdf.py` | fills the PDF form (tested: the ground truth through this code reproduces all 50 golden cards) |
| `scribe/score.py` | the accuracy calculation |

## Rough edges

- One reading per recording; no measurement of run-to-run variation.
- Each checked item carries the words it was heard in, and code drops an item whose words are in no
  transcript. In this run that check never fired, so it is a seat belt I cannot yet show working on real
  data, only in a test.
- **The 35 "held-out" recordings are not perfectly unseen.** Before the split was decided, the ground
  truth of all 50 was skimmed to understand the data format. A few examples in the prompt and in the
  vocabulary hint given to speech-to-text come from that skim and belong to held-out recordings ("BP not
  taken", "last four unknown", "cling film", "SOFTT-W", "moxifloxacin"), and the body-map table was
  written with those notes in view. So 92.9% is somewhat optimistic for truly new recordings. The clean
  fix is to remove those examples and repeat the run (about $2); I left the run as it is and say so
  rather than present a number that does not match the code.
- A card has one row per limb for a tourniquet and four columns for vital signs. A second tourniquet on
  the same limb, a junctional tourniquet's time, or a fifth set of observations goes to the notes and
  into the review file.
- No handling of a failed call inside a run: it stops at that recording, and a re-run continues from
  what is saved.

## How AI coding tools were used

Built in one sitting with Claude Code (Claude Fable 5.2). The exported session is in [`ai-log/`](ai-log).

- **How I started it:** analysis only, no code. Read everything, check current versions online instead
  of trusting memory, list the open questions with default answers, propose a plan and the top three
  options for each part of the stack, then stop and wait for my answers.
- **Delegated:** reading the form and the data, all code and tests, the model and price research against
  live documentation, the experiments.
- **Decided by me:** what the headline number is; the 15/35 split against tuning to the answers; a $10
  spending cap with "check the key's limit first, save every result, ask before anything costly"; a
  repository without the studio's data.
- **Where the first plan was changed by evidence:** one speech-to-text system became three after the
  bake-off; a transcription model was rejected for inventing fluent text; "accuracy over all fields" was
  demoted once an empty card scored 84.5% on it.
- **Reviewed, not trusted:** I had a separate review agent read the finished code against the brief. It
  found five real defects (a junctional tourniquet's time was lost; two tourniquets on one limb were
  merged silently; the quote check matched parts of words; a limb with no side ticked both sides; a fifth
  set of vital signs was dropped). All five were fixed. It also found that a few prompt examples come from
  held-out recordings; I chose to disclose that (see "Rough edges") rather than re-run after seeing the
  held-out errors.
- **Checked rather than trusted:** every gate is a command (`ruff`, `pytest`, the scoring script); the PDF
  writer is proven against the 50 golden cards; the full run happened once, after the tuning set looked
  right.
- **Before publishing:** a scan of every file for keys and personal data. The brief's own text is not
  published; [`docs/BRIEF.md`](docs/BRIEF.md) summarises it.
