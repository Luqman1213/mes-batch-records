"""Review by exception over the electronic batch record, and the release decision."""
from __future__ import annotations

from dataclasses import dataclass

from .dataintegrity import Finding, check
from .ebr import BatchRecord
from .recipe import Recipe

SEV = {"critical": 0, "major": 1, "minor": 2}


@dataclass
class Exception_:
    severity: str
    kind: str              # cpp-excursion | phase-duration | phase-status | data-integrity
    phase_id: str
    detail: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.kind} {self.phase_id}: {self.detail}"


def cpp_exceptions(br: BatchRecord, recipe: Recipe) -> list[Exception_]:
    out = []
    for ph in recipe.phases:
        for p in ph.parameters:
            for e in br.entries_for(ph.phase_id, p.name):
                v = e.numeric
                if v is None or p.contains(v):
                    continue
                sev = "critical" if p.critical else "major"
                out.append(Exception_(sev, "cpp-excursion", ph.phase_id,
                                      f"{p.name} recorded {v:g} {e.unit or p.unit}, limits "
                                      f"{p.low:g}-{p.high:g} {p.unit}"))
    return out


def duration_exceptions(br: BatchRecord, recipe: Recipe) -> list[Exception_]:
    out = []
    for ph in recipe.phases:
        ex = br.execution(ph.phase_id)
        if ex is None or ex.duration_min is None:
            continue
        lo, hi = ph.duration_min
        if not (lo <= ex.duration_min <= hi):
            out.append(Exception_("major", "phase-duration", ph.phase_id,
                                  f"ran {ex.duration_min:.1f} min against a window of "
                                  f"{lo:.0f}-{hi:.0f} min"))
    return out


def status_exceptions(br: BatchRecord) -> list[Exception_]:
    return [Exception_("critical" if e.status == "aborted" else "major", "phase-status",
                       e.phase_id, f"phase status '{e.status}'")
            for e in br.executions if e.status != "complete"]


def review(br: BatchRecord, recipe: Recipe) -> list[Exception_]:
    out = cpp_exceptions(br, recipe) + duration_exceptions(br, recipe) + status_exceptions(br)
    out += [Exception_(f.severity, "data-integrity", f.target.split("/")[0],
                       f"{f.principle}: {f.detail}") for f in check(br, recipe)]
    return sorted(out, key=lambda x: (SEV[x.severity], x.phase_id))


def disposition(exceptions: list[Exception_]) -> str:
    if any(e.severity == "critical" for e in exceptions):
        return "REJECT - quality review required before disposition"
    if any(e.severity == "major" for e in exceptions):
        return "HOLD - deviation report required before release"
    if exceptions:
        return "RELEASE with comment"
    return "RELEASE - no exceptions"
