"""ALCOA+ and 21 CFR Part 11 checks on the batch record and its audit trail.

ALCOA+: attributable, legible, contemporaneous, original, accurate, plus complete, consistent,
enduring and available. An inspector reads the audit trail before the batch record, so these
are the findings that decide whether a record is defensible, independent of whether the product
was any good.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from .ebr import BatchRecord
from .recipe import Recipe

CONTEMPORANEOUS_LIMIT_MIN = 30      # an entry recorded long after the phase is not contemporaneous


@dataclass
class Finding:
    principle: str          # attributable | contemporaneous | original | accurate | complete
    severity: str           # critical | major | minor
    target: str
    detail: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.principle}: {self.target} - {self.detail}"


def attributable(br: BatchRecord) -> list[Finding]:
    out = []
    for e in br.entries:
        if e.source == "operator" and not e.user:
            out.append(Finding("attributable", "critical", f"{e.phase_id}/{e.name}",
                               "manual entry with no user id"))
    for a in br.audit:
        if not a.user:
            out.append(Finding("attributable", "critical", a.target,
                               f"audit event '{a.action}' with no user id"))
    for ex in br.executions:
        if not ex.operator:
            out.append(Finding("attributable", "major", ex.phase_id, "phase executed with no operator"))
    return out


def contemporaneous(br: BatchRecord, limit_min: float = CONTEMPORANEOUS_LIMIT_MIN) -> list[Finding]:
    out = []
    for e in br.entries:
        ex = br.execution(e.phase_id)
        if ex is None:
            continue
        end = ex.completed or ex.started
        late = (e.recorded - end).total_seconds() / 60
        if late > limit_min:
            out.append(Finding("contemporaneous", "major", f"{e.phase_id}/{e.name}",
                               f"recorded {late:.0f} min after the phase ended"))
        if e.recorded < ex.started - timedelta(minutes=1):
            out.append(Finding("contemporaneous", "critical", f"{e.phase_id}/{e.name}",
                               "recorded before the phase started"))
    return out


def original(br: BatchRecord) -> list[Finding]:
    """Every change to a recorded value must be in the audit trail, with a reason."""
    out = []
    for a in br.audit:
        if a.action in ("modify", "delete"):
            if not a.reason:
                out.append(Finding("original", "critical", a.target,
                                   f"{a.action} by {a.user} with no reason recorded"))
            if not a.old_value and a.action == "modify":
                out.append(Finding("original", "major", a.target,
                                   "modification without the previous value"))
    changed = {a.target for a in br.audit if a.action == "modify"}
    signed_phases = {s.phase_id for s in br.signatures}
    for target in changed:
        phase = target.split("/")[0]
        if phase in signed_phases:
            sign_time = min(s.signed for s in br.signatures if s.phase_id == phase)
            for a in br.audit:
                if a.target == target and a.action == "modify" and a.timestamp > sign_time:
                    out.append(Finding("original", "critical", target,
                                       f"value changed by {a.user} after the phase was signed"))
    return out


def accurate(br: BatchRecord, recipe: Recipe) -> list[Finding]:
    out = []
    for ph in recipe.phases:
        for p in ph.parameters:
            for e in br.entries_for(ph.phase_id, p.name):
                v = e.numeric
                if v is None:
                    out.append(Finding("accurate", "major", f"{ph.phase_id}/{p.name}",
                                       f"value '{e.value}' is not numeric"))
                elif e.unit and p.unit and e.unit != p.unit:
                    out.append(Finding("accurate", "critical", f"{ph.phase_id}/{p.name}",
                                       f"recorded in {e.unit} but the recipe specifies {p.unit}"))
    return out


def complete(br: BatchRecord, recipe: Recipe) -> list[Finding]:
    out = []
    for ph in recipe.phases:
        ex = br.execution(ph.phase_id)
        if ex is None:
            out.append(Finding("complete", "critical", ph.phase_id,
                               "phase in the recipe is missing from the batch record"))
            continue
        if ex.status == "complete" and ex.completed is None:
            out.append(Finding("complete", "critical", ph.phase_id,
                               "phase marked complete without a completion timestamp"))
        for p in ph.cpps:
            if not br.entries_for(ph.phase_id, p.name):
                out.append(Finding("complete", "critical", f"{ph.phase_id}/{p.name}",
                                   "no recorded value for a critical process parameter"))
        required = ph.signature or "none"
        got = {s.meaning for s in br.signatures_for(ph.phase_id)}
        if required.startswith("operator") and "performed" not in got:
            out.append(Finding("complete", "critical", ph.phase_id,
                               "missing 'performed' signature required by the recipe"))
        if "supervisor" in required and "verified" not in got:
            out.append(Finding("complete", "critical", ph.phase_id,
                               "missing 'verified' signature required by the recipe"))
    for s in br.signatures:
        same = [x for x in br.signatures_for(s.phase_id)]
        users = {x.user for x in same}
        meanings = {x.meaning for x in same}
        if {"performed", "verified"} <= meanings and len(users) == 1:
            out.append(Finding("complete", "critical", s.phase_id,
                               f"performed and verified by the same user ({s.user}); "
                               "four-eyes principle not met"))
            break
    return out


def check(br: BatchRecord, recipe: Recipe) -> list[Finding]:
    order = {"critical": 0, "major": 1, "minor": 2}
    findings = (attributable(br) + contemporaneous(br) + original(br)
                + accurate(br, recipe) + complete(br, recipe))
    seen, unique = set(), []
    for f in findings:
        key = (f.principle, f.target, f.detail)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return sorted(unique, key=lambda f: (order[f.severity], f.principle, f.target))
