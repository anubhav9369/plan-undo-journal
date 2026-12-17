# plan-undo-journal

Can this executed plan actually be undone?

Part of the trustworthy-agentic-ai series (BRJP26100123 — Building
Trustworthy AI Systems through Explainability and Human-in-the-Loop
Control). When an agent acts on a human-approved plan, every step it
executes should leave a way back: an automatic undo command, a manual
note a human can follow, or an honest "this cannot be undone". This
tool reads the plan plus the undo journal the executor wrote and
answers one question: if something goes wrong now, how much of this
can we take back?

## Verdicts

| Verdict | Meaning | Exit |
|---|---|---|
| `RECOVERABLE` | every executed step has a verified undo path | 0 |
| `PARTIAL` | undo exists for most steps, but there are gaps | 1 |
| `STUCK` | an irreversible step ran with no undo path at all | 2 |

Bad input exits 3.

## What it flags

- **Blocker** — an irreversible step executed with no undo recorded,
  or with the journal admitting no undo exists.
- **Warning** — a reversible step with no undo; an `auto` undo with no
  command; a `manual` undo with no note for the human; an undo path
  that was recorded but never verified; duplicate journal entries
  (only the latest counts); journal entries for steps not in the plan.

It also prints the undo order — reverse of execution order — and the
steps that were never executed (no journal entry).

## Usage

```bash
python3 plan_undo_journal.py examples/plan.json examples/journal.jsonl
python3 plan_undo_journal.py examples/plan.json examples/stuck-journal.jsonl
python3 plan_undo_journal.py examples/plan.json examples/journal.jsonl --json
```

The clean example (refund batch, every undo verified) audits
`RECOVERABLE`; the stuck example — refunds issued with `undo: none`,
receipt emails sent with nothing recorded — audits `STUCK`.

## Journal format

One JSON object per line:

```json
{"step_id": "s3", "executed_at": "2026-12-17T09:05:00+05:30",
 "undo": {"kind": "manual", "note": "Reverse each refund in the gateway dashboard."},
 "verified": true}
```

`undo.kind` is `auto` (needs `command`), `manual` (needs `note`), or
`none`. `verified` means someone actually checked the undo works —
an untested undo is a hope, not a path back.

## Tests

```bash
python3 -m unittest discover tests
```

12 stdlib tests, no dependencies.
