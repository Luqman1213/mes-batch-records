"""The electronic batch record and its audit trail.

An EBR is the executed recipe: every phase that ran, every value the operator or the DCS
recorded, and every electronic signature. The audit trail is the separate, append-only log of
who did what and when. Review and release depend on both, so they are loaded together here.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

SIGNATURE_MEANINGS = {"performed", "verified", "approved", "reviewed"}
AUDIT_ACTIONS = {"create", "modify", "delete", "sign", "start", "complete", "abort", "comment"}


class EBRError(ValueError):
    pass


def _ts(v: str) -> datetime:
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError as e:
        raise EBRError(f"bad timestamp {v!r}") from e


@dataclass
class Entry:
    """One recorded value in the batch record."""
    phase_id: str
    name: str
    value: float | str
    unit: str
    recorded: datetime
    source: str            # dcs | operator | lims
    user: str

    @property
    def numeric(self) -> float | None:
        try:
            return float(self.value)
        except (TypeError, ValueError):
            return None


@dataclass
class Signature:
    phase_id: str
    user: str
    role: str
    meaning: str
    signed: datetime


@dataclass
class AuditEvent:
    timestamp: datetime
    user: str
    action: str
    target: str
    old_value: str
    new_value: str
    reason: str


@dataclass
class PhaseExecution:
    phase_id: str
    started: datetime
    completed: datetime | None
    status: str            # complete | aborted | skipped
    operator: str

    @property
    def duration_min(self) -> float | None:
        if self.completed is None:
            return None
        return round((self.completed - self.started).total_seconds() / 60, 2)


@dataclass
class BatchRecord:
    batch_id: str
    recipe_id: str
    recipe_version: str
    product: str
    unit: str
    executions: list[PhaseExecution] = field(default_factory=list)
    entries: list[Entry] = field(default_factory=list)
    signatures: list[Signature] = field(default_factory=list)
    audit: list[AuditEvent] = field(default_factory=list)

    def execution(self, phase_id: str) -> PhaseExecution | None:
        return next((e for e in self.executions if e.phase_id == phase_id), None)

    def entries_for(self, phase_id: str, name: str | None = None) -> list[Entry]:
        return [e for e in self.entries
                if e.phase_id == phase_id and (name is None or e.name == name)]

    def signatures_for(self, phase_id: str) -> list[Signature]:
        return [s for s in self.signatures if s.phase_id == phase_id]

    @property
    def started(self) -> datetime:
        return min(e.started for e in self.executions)

    @property
    def completed(self) -> datetime | None:
        ends = [e.completed for e in self.executions if e.completed]
        return max(ends) if ends else None


def _rows(path: Path) -> list[dict]:
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        return [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
                for r in csv.DictReader(f)]


def load_batch_record(path: Path, audit_path: Path | None = None) -> BatchRecord:
    rows = _rows(path)
    header = next((r for r in rows if r.get("record") == "HEADER"), None)
    if header is None:
        raise EBRError(f"{Path(path).name}: no HEADER row")
    br = BatchRecord(header["batch_id"], header["recipe_id"], header["recipe_version"],
                     header.get("product", ""), header.get("unit", ""))
    for r in rows:
        kind = r.get("record")
        if kind == "PHASE":
            br.executions.append(PhaseExecution(
                r["phase_id"], _ts(r["started"]),
                _ts(r["completed"]) if r.get("completed") else None,
                r.get("status", "complete"), r.get("operator", "")))
        elif kind == "ENTRY":
            br.entries.append(Entry(r["phase_id"], r["name"], r["value"], r.get("unit_eng", ""),
                                    _ts(r["recorded"]), r.get("source", "dcs"), r.get("user", "")))
        elif kind == "SIGN":
            meaning = r.get("meaning", "")
            if meaning not in SIGNATURE_MEANINGS:
                raise EBRError(f"{Path(path).name}: signature meaning '{meaning}' is not one of "
                               f"{sorted(SIGNATURE_MEANINGS)}")
            br.signatures.append(Signature(r["phase_id"], r["user"], r.get("role", ""), meaning,
                                           _ts(r["signed"])))
    if not br.executions:
        raise EBRError(f"{Path(path).name}: batch record contains no executed phases")
    if audit_path is not None:
        for r in _rows(audit_path):
            if r.get("batch_id") and r["batch_id"] != br.batch_id:
                continue
            action = r.get("action", "")
            if action not in AUDIT_ACTIONS:
                raise EBRError(f"{Path(audit_path).name}: unknown audit action '{action}'")
            br.audit.append(AuditEvent(_ts(r["timestamp"]), r.get("user", ""), action,
                                       r.get("target", ""), r.get("old_value", ""),
                                       r.get("new_value", ""), r.get("reason", "")))
        br.audit.sort(key=lambda a: a.timestamp)
    return br
