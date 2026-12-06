# Plan

Brief: `docs/TASK.md` (local; summary in `docs/BRIEF.md`). Deadline: Monday 07.12.2026, 16:00 Sofia time. Budget: 3–4 hours. A 45-minute
conversation follows on 08.12.2026, so every decision must be simple and easy to explain. This file holds
the decisions taken, the state of the work and what is next; the design and the run steps go to `README.md`.

## The idea in one paragraph

Speech → transcript → a strict card schema filled by an LLM where **every value must quote the words it
came from** → code drops any value whose quote is not in the transcript → values normalised to the form's
own vocabulary → PDF filled → scored against the ground truth. The danger named in the brief is a made-up
detail, so a blank field is the safe default and the score reports invented values separately.

## Decisions taken (developer, 05.12.2026)

1. **Headline number:** recall on the values the handover gave; invented values, precision and the
   all-fields accuracy reported beside it. Empty cards already score 84.5% on all-fields accuracy, which
   is why it is not the headline.
2. **No tuning to the answers:** prompt and rules are tuned on 15 recordings (the first 15 by file name);
   the score is reported for all 50 and for the 35 untouched ones separately.
3. **Publication:** a GitHub repository under the `big-crazy-robot` account - created private, made
   public on the developer's instruction the same day, so reviewers need no invitation; our transcripts and filled cards are in it (`output/`), the studio's `data/` is not. The brief asks
   only for "repo link/zip, filled cards and README", so this fits it. The repo-local git identity is set.
4. **Spending cap on the provided key:** $10.
5. **AI log:** the redacted export ships as optional evidence. Before publishing, remove personal data
   from everything that ships, `management/logs/` included: e-mail addresses, names of other projects on
   the disk, tokens and the like.

## Decisions taken while building (assistant, shown to the developer in the report)

- **Three speech-to-text systems together** (`elevenlabs/scribe-v2`, `openai/gpt-transcribe`,
  `assemblyai/universal-3-6-pro`), all sent to one extraction call. Bake-off on six tuning recordings:
  no single winner; `openai/whisper-large-v3` collapsed on the noisiest file; `google/gemini-3.5-transcribe`
  wrote fluent text that was partly made up. Two -> three transcripts: same recall on the tuning set,
  wrong values 11 -> 6.
- **Extraction model:** `anthropic/claude-sonnet-5.5`, one strict structured-output call per recording.
  No comparison run with another model was made.
- **Evidence quotes per item** (injury, tourniquet, vitals set, medication), not per field; code drops an
  item whose quote is in no transcript. It never fired in the full run.
- **Body map:** the model names a body part and side from a closed list; a table in code maps it to regions.
- **Output is tracked** in `output/` (transcripts, cached model answers, cards, review files, PDFs, score).

## State (05.12.2026)

- Done: steps 1-7. Result: 93.9% recall on all 50, 92.9% on the 35 held out, 16 invented values;
  details and failure analysis in `README.md`. Spent $2.78 of the $10 key.
- Not done: step 6 was done on the tuning set only (two prompt rounds); nothing was tuned after the
  held-out score was seen.
- Published: https://github.com/big-crazy-robot/casualty-card-scribe (public). The commit e-mail stays
  as the developer set it.
- Next (the developer's): edit the AI-tools section of the README, reply to the email with the link.
- Independent review (05.12.2026) found, and these were fixed: a junctional tourniquet's time was lost,
  conflicting values of two tourniquets on one limb were merged silently, the quote check matched parts
  of words, a limb with no side ticked both sides, a fifth set of vitals was dropped. Found and disclosed
  in the README, not fixed: a few prompt examples and vocabulary terms come from held-out recordings.
- Decided by the developer (05.12.2026): ship as is with the disclosure; no second full run.
- Personal data removed from what ships: the session log under `management/logs/` (e-mail address, the
  folder named after the developer) and the exported AI log (`ai-log/`, redacted by
  `scripts/export_ai_log.py`).
- Submitted 05.12.2026: the repository link was sent in reply to the recruiter's thread; the README's
  AI-tools section is final; the six step tasks were closed on 07.12.2026.

## Steps

Each step becomes a task in `management/tasks/` before it starts (`python management/new.py task …`).

0. **Setup** (done 05.12.2026 outside this repository): folders, rules, skills, hooks, tracker, data
   unpacked, this plan. The key from `.env.rtf` still has to go into `.env`.
1. **Skeleton (15 min).** `pyproject.toml` with uv, Ruff, pytest; package layout (`scribe/`); settings
   from `.env`; one fake-model test; the gates in `CLAUDE.md` pass.
   Done: `uv run pytest` and `uv run ruff check .` green.
2. **Transcripts (30–40 min).** Decision 1; transcribe all 50 into `out/transcripts/*.txt` with a disk
   cache (never pay twice for the same file). Read five noisy and two two-speaker transcripts by eye.
   Done: 50 transcripts; a one-line note on quality per noise level.
3. **Card schema and extraction (60 min).** A Pydantic model generated from the ground-truth keys
   (139 fields + `injury_boxes`), each value paired with an evidence quote. Allowed values come from the
   PDF combo boxes and the brief (AVPU, pain scale, evac category, routes). Prompt explains MIST, battle
   roster, "Cat A" / "T1" = urgent, "last four". Code checks: quote found in the transcript (normalised
   for case and spacing), value in its allowed list, formats (date "DD-MON-YY", time "HHMM"); a failed
   check blanks the value and logs why. Injury locations → body-map regions: the model picks from the
   163 region names; code rejects unknown names.
   Done: a JSON card per recording in `out/cards/`; unit tests on the checks with a fake model.
4. **Scoring (30 min).** `scribe.score` compares `out/cards/` with `data/output-true-values.json`:
   - **recall on filled fields** — of the values the handover gave, how many we got exactly right;
   - **invented values** — fields we filled where the truth is blank (the dangerous error);
   - **exact field accuracy** over all fields (looks high because most fields are blank; reported, not
     headlined);
   - body map as set overlap (precision / recall over regions);
   - per field group (identity, evac, mechanism, tourniquets, signs, treatments, notes) and the worst 10 fields.
   Text fields compared after normalisation (case, spaces); notes scored separately and loosely.
   Done: one table in the terminal and `out/score.json`; the numbers go to the README.
5. **Fill the PDFs (20 min).** Fill `tccc-card-blank.pdf` with the values and checkboxes via
   `field_map.json`, including `repeated_on_back`; write `out/pdf/handover-xxx.pdf`; open two and compare
   with `data/golden-cards/` by eye.
   Done: 50 filled PDFs.
6. **One improvement round (30 min).** Fix the worst field group from step 4 at the cause (prompt,
   normalisation or transcript), re-run, record before and after.
7. **README (30 min), written for a founder.** What it does in five lines; how to run; the decisions and
   why (transcription choice, evidence quotes, blanks over guesses, scoring); the numbers; where it fails
   (noisy radio, two speakers, contradictions such as an analgesic withheld because of an allergy); what
   next (a medic-confirmation screen for low-confidence fields, on-device speech and model, confidence
   per field); how AI coding tools were used — what was delegated, what was reviewed or rewritten, where
   the assistant was overruled (keep a short running list during the work).
8. **Package and send** — after the developer's yes: repo or zip, the reply email.

## Notes kept while working

- Delegated to the assistant:
- Reviewed or rewritten by hand:
- Pushed back on:
