# Casualty Card Scribe — recorded handovers to filled TCCC cards

The base setup of this repository (this file, `PLAN.md`, `docs/TASK.md`, `.gitignore`, `.env.example`,
the `.claude/` folder with rules, skills, hooks and settings, `.mcp.json`, `management/` and
`scripts/export_ai_log.py`) was made on 05.12.2026 by a Claude Code session outside this repository. The
tooling was copied from another of the developer's projects; see "Copied configuration" below.

## What this is

A take-home exercise for an AI Engineer role at an early-stage startup (a venture studio builds it). The
full brief is `docs/TASK.md` (kept local and git-ignored; a summary is in `docs/BRIEF.md`) — read it first. In short: 50 recorded casualty handovers (`.wav`, synthetic
voices, clean to very noisy, some over a radio link, some with two speakers) must become 50 filled TCCC
cards (the casualty card that travels with the patient). Missing or invented details are dangerous: a
blank field means "the handover never said it".

- **Deadline:** Monday 07.12.2026, 16:00 Sofia time — 24 hours before the follow-up call (Tuesday
  08.12.2026, 16:00–16:45, Google Meet, 45 minutes on thinking, decisions and workflow).
- **Time budget:** 3–4 hours of work. They judge scoping, tool choice, how well the cards match the
  ground truth, how AI coding tools were used (what was delegated, reviewed, rewritten, pushed back on)
  and how clearly it is explained to a founder. Rough edges are fine if the README names them.
- **Deliverables:** a small repo that runs (GitHub link or zip); the filled cards; a % accuracy against
  `data/output-true-values.json` and how it is calculated; a short README — how we thought, the
  decisions, what is next.
- **Submission:** a reply to the email thread with the venture-studio recruiter that sent the brief. Publishing,
  pushing and the reply are the developer's decisions — never commit, push to a remote, create a GitHub
  repository or send anything without the developer's explicit yes.
- **What follows:** a 45-minute conversation about the solution. Every design choice must be one the
  developer can explain; prefer simple, explicit code over clever code.

The working plan, steps and open decisions are in `PLAN.md`.

## The data (in `data/`, as received)

- `recordings/` — 50 handovers, 7–61 s each, about 33 minutes in total.
- `tccc-card-blank.pdf` — the fillable card: a plain AcroForm (`NeedAppearances` on, no XFA), 2 pages,
  306 widgets: 203 checkboxes, 84 text fields, 19 combo boxes. The combo boxes carry the allowed values,
  e.g. AVPU "A - Alert" … "U - Unresp" and pain "0 None" … "10 …".
- `output-true-values.json` — the ground truth: a list of 50 records, one per file, 139 fields each plus
  `injury_boxes` (a list of body-map regions). On average about 23 fields and 3–4 regions are filled per
  card; most fields are blank on purpose.
- `field_map.json` — `fields` (ground-truth key → PDF field name), `repeated_on_back` (battle roster and
  evac category are written on page 2 as well), `injury_boxes` (163 body-map regions → PDF checkbox).
- `golden-cards/` — the ground truth filled into the PDF, one per recording.
- Value formats seen in the ground truth: name "Surname, First"; date "03-NOV-26"; time "2040"; pulse
  "98 radial"; evac category as three booleans (urgent / priority / routine; "Cat A" and "T1" mean urgent);
  battle roster number only when the handover gives it (11 of 50); notes as free text such as
  "Injuries: right hip: pain, unable to weight bear; fentanyl withheld (opioid allergy)".

The data was given for this exercise only. Whether it goes into the repository is an open decision in
`PLAN.md`; until then `data/` is git-ignored.

## Working with the developer

- **Everything in this repository is in English**: code, comments, commit messages, `README.md`,
  `PLAN.md`, `CLAUDE.md`, rules, skills. Only the chat with the developer follows the language of their
  message (rule `response-style`).
- The developer writes the code with the assistant; propose, explain and implement step by step, and keep
  `PLAN.md` current (what is done, what is next).
- **Secrets.** The brief came with a funded OpenRouter key in `.env.rtf` (as received, an RTF wrapper).
  Never open or print `.env` or `.env.rtf`; the developer moves the key into `.env`
  (`.env.example` lists the variables). Both are git-ignored.

## Tasks and bugs

The project keeps its own tracker under `management/`: one markdown file per task or bug, created with
`python management/new.py`, decisions in `management/decisions/`, the automatic session log in
`management/logs/`. Rule: `project-tracking`; mechanics: skill `dev-management`; overview:
`management/README.md`. Each step of `PLAN.md` becomes a task before it starts, and is closed when its
Done criteria are checked. With a 3–4 hour budget keep entries short — one or two lines of Done criteria.

## Stack (default; confirm in `PLAN.md`)

Python 3.14 with uv; Pydantic for the card schema; the LLM through OpenRouter's OpenAI-compatible API with
structured output; speech-to-text decided in step 2 of `PLAN.md`; PyMuPDF or pypdf to fill the form;
pytest and Ruff. Model ids change often — before writing a default model id, check the provider's current
documentation (rule `web-search-when-in-doubt`), never take it from memory.

## Branch and runtime

One branch, `main`; no remote until the developer publishes. Nothing is deployed: everything runs locally
as a command-line pipeline.

## Gates

Set up with the first code (step 1 of `PLAN.md`); all must pass before a commit:

- `uv run ruff check .` and `uv run ruff format --check .` (`.claude/` and `management/` excluded: copied
  tooling is never reformatted);
- `uv run pytest` — unit tests with a fake model, no network;
- the scoring script over all 50 recordings — the accuracy number in the README comes from its last run.

## Copied configuration

- `.claude/rules/` — general working rules (before starting work, access checks, response style, session
  budget, web search when in doubt, working autonomously, architectural forks, code quality, finishing
  work, merge conflicts, project tracking, Serena). Where a rule names a folder, command or tracker of the
  source project that does not exist here, apply the rule's intent only.
- `.claude/skills/` — `dev-ai-llm-engineering` (LLM, structured output and RAG reference),
  `dev-ai-prompt-generation`, `dev-ai-tests`, `dev-management`, `dev-pr-review`. Placeholders in them stand
  for the source project's parts; use their general guidance. The three `dev-ai-*` skills are kept local (git-ignored).
- `.claude/agents/change-reviewer.md`, `.claude/workflows/`, `.claude/hooks/` (usage limits, work audit,
  sound — thin launchers), `.claude/bin/` (their Windows binaries; git-ignored), `.claude/settings.json`,
  `.claude/usage-limits-config.json`, `.mcp.json` (Serena, Context7). The work-audit hook writes session
  events to `management/logs/`.
- Git ignores secrets, environments, caches and generated output; `data/` until the developer decides.

## The AI conversation log

The brief asks how AI coding tools were used ("we just want to hear about it"); an exported log is
optional evidence. `python scripts/export_ai_log.py` exports this project's Claude Code sessions to
Markdown in `ai-log/`, replacing e-mail addresses, the user folder and every term in the git-ignored
`scripts/redact.local.txt`. Whether to ship it is an open decision in `PLAN.md`. The setup session ran
outside this repository and is not included.

The brief's own text is not published: after every new export, replace the result of each read of
`docs/TASK.md` in `ai-log/` with "[The brief's text is not published; a summary is in docs/BRIEF.md.]",
and check that no sentence of the brief remains before committing.
