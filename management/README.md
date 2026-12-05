# Management

Tasks, bugs, decisions and the automatic work log of this project, as plain markdown files. The rules are
in [project-tracking](../.claude/rules/project-tracking.md), the mechanics in the
[dev-management](../.claude/skills/dev-management/SKILL.md) skill.

- **`tasks/`** — one file per task, `tasks/<area>/TASK-XXXX-<slug>.md`; closed ones move to `tasks/done/`.
- **`bugs/`** — one file per bug, `bugs/<area>/BUG-XXXX-<slug>.md`; closed ones move to `bugs/done/`.
- **`decisions/`** — one record per settled design fork, `ADR-NNNN-<slug>.md`, with the options and the
  reason; useful for the follow-up conversation.
- **`logs/`** — written by a Claude Code hook: the sequence of work per session. Never edited by hand.

Areas: `stt`, `extract`, `schema`, `score`, `pdf`, `docs`, `platform`.

```bash
python management/new.py task --module=stt --priority=P1 --title="Transcribe the 50 handovers"
python management/new.py bug  --found=app --module=extract --severity=P1 --title="Evac category filled although the handover never gave it"
python management/new.py index    # after a hand edit: a status change, a git mv into done/
```

Standard-library Python, no dependencies.
