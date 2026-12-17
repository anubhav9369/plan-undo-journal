#!/usr/bin/env python3
"""plan-undo-journal: can this executed plan actually be undone?

Part of the trustworthy-agentic-ai series (BRJP26100123). An agent that
acts on a human-approved plan should leave behind, for every step it
executed, a way back: an automatic undo command, a manual note a human
can follow, or an honest "this cannot be undone". This tool reads the
plan plus the undo journal the executor wrote and answers one question:
if something goes wrong now, how much of this can we take back?

Verdicts:
  RECOVERABLE  every executed step has a verified undo path
  PARTIAL      undo exists for most steps, but there are gaps to close
  STUCK        an irreversible step ran with no undo path at all

Exit codes: 0 RECOVERABLE, 1 PARTIAL, 2 STUCK, 3 bad input.
"""
import argparse
import json
import sys

UNDO_KINDS = ("auto", "manual", "none")


def load_plan(path):
    with open(path) as f:
        plan = json.load(f)
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("plan has no steps list")
    seen = set()
    for step in steps:
        sid = step.get("id")
        if not sid:
            raise ValueError("a plan step is missing its id")
        if sid in seen:
            raise ValueError(f"duplicate step id in plan: {sid}")
        seen.add(sid)
    return plan


def load_journal(path):
    entries = []
    with open(path) as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"journal line {lineno} is not valid JSON: {e}")
    return entries


def audit(plan, journal):
    """Return (verdict, findings, undo_sequence).

    findings: list of dicts {level, step_id, message}; level is
    'blocker' or 'warning'. undo_sequence lists step ids in the order
    their undos must run: reverse execution order.
    """
    steps = {s["id"]: s for s in plan["steps"]}
    findings = []

    def flag(level, step_id, message):
        findings.append({"level": level, "step_id": step_id, "message": message})

    # Latest journal entry per step wins; duplicates are worth flagging.
    latest = {}
    execution_order = []
    for entry in journal:
        sid = entry.get("step_id")
        if sid not in steps:
            flag("warning", sid, "journal entry for a step that is not in the plan")
            continue
        if sid in latest:
            flag("warning", sid, "duplicate journal entries; only the latest counts")
        else:
            execution_order.append(sid)
        latest[sid] = entry

    for sid in execution_order:
        step = steps[sid]
        entry = latest[sid]
        undo = entry.get("undo") or {}
        kind = undo.get("kind")
        irreversible = bool(step.get("irreversible"))

        if kind not in UNDO_KINDS:
            if irreversible:
                flag("blocker", sid,
                     "irreversible step executed with no undo recorded")
            else:
                flag("warning", sid, "executed step has no undo recorded")
            continue
        if kind == "none":
            if irreversible:
                flag("blocker", sid,
                     "irreversible step executed and journal admits no undo exists")
            else:
                flag("warning", sid, "journal says no undo exists for this step")
            continue
        if kind == "auto" and not undo.get("command"):
            flag("warning", sid, "auto undo declared but no command recorded")
        if kind == "manual" and not undo.get("note"):
            flag("warning", sid, "manual undo declared but no note for the human")
        if not entry.get("verified"):
            flag("warning", sid, "undo path recorded but never verified")

    # Steps the journal never mentions were not executed (or not logged).
    not_executed = [sid for sid in steps if sid not in latest]

    if any(f["level"] == "blocker" for f in findings):
        verdict = "STUCK"
    elif findings:
        verdict = "PARTIAL"
    else:
        verdict = "RECOVERABLE"

    undo_sequence = [
        sid for sid in reversed(execution_order)
        if (latest[sid].get("undo") or {}).get("kind") in ("auto", "manual")
    ]
    return verdict, findings, undo_sequence, not_executed


def render(plan, verdict, findings, undo_sequence, not_executed):
    lines = [f"# Undo journal audit — {plan.get('plan_id', 'plan')}",
             "", f"**Verdict: {verdict}**", ""]
    if findings:
        lines.append("## Findings")
        for f in findings:
            lines.append(f"- [{f['level'].upper()}] `{f['step_id']}` — {f['message']}")
        lines.append("")
    else:
        lines.append("Every executed step has a verified undo path.")
        lines.append("")
    if undo_sequence:
        lines.append("## Undo order (reverse of execution)")
        for i, sid in enumerate(undo_sequence, 1):
            lines.append(f"{i}. `{sid}`")
        lines.append("")
    if not_executed:
        lines.append("## Not executed (no journal entry)")
        for sid in not_executed:
            lines.append(f"- `{sid}`")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plan", help="plan JSON file")
    parser.add_argument("journal", help="undo journal JSONL file")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    try:
        plan = load_plan(args.plan)
        journal = load_journal(args.journal)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 3

    verdict, findings, undo_sequence, not_executed = audit(plan, journal)

    if args.json:
        print(json.dumps({
            "plan_id": plan.get("plan_id"),
            "verdict": verdict,
            "findings": findings,
            "undo_sequence": undo_sequence,
            "not_executed": not_executed,
        }, indent=2))
    else:
        print(render(plan, verdict, findings, undo_sequence, not_executed))

    return {"RECOVERABLE": 0, "PARTIAL": 1, "STUCK": 2}[verdict]


if __name__ == "__main__":
    raise SystemExit(main())
