"""Deviation, CAPA and change-control register: states, ageing and overdue items."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

KINDS = {"deviation", "capa", "change-control"}
STATES = {"open", "investigation", "implementation", "effectiveness-check", "closed", "cancelled"}
CLOSED = {"closed", "cancelled"}
TARGET_DAYS = {"deviation": 30, "capa": 90, "change-control": 60}


class RegisterError(ValueError):
    pass


@dataclass
class Record:
    id: str
    kind: str
    title: str
    opened: date
    due: date
    state: str
    owner: str
    severity: str          # critical | major | minor
    linked_batch: str = ""
    linked_system: str = ""

    def age_days(self, today: date) -> int:
        return (today - self.opened).days

    def overdue_days(self, today: date) -> int:
        return max(0, (today - self.due).days) if self.state not in CLOSED else 0

    @property
    def is_open(self) -> bool:
        return self.state not in CLOSED


def load_register(path: Path) -> list[Record]:
    out = []
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        for n, r in enumerate(csv.DictReader(f), start=2):
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            if r["kind"] not in KINDS:
                raise RegisterError(f"{path.name}:{n}: kind '{r['kind']}' is not one of {sorted(KINDS)}")
            if r["state"] not in STATES:
                raise RegisterError(f"{path.name}:{n}: state '{r['state']}' is not one of {sorted(STATES)}")
            out.append(Record(r["id"], r["kind"], r["title"],
                              datetime.fromisoformat(r["opened"]).date(),
                              datetime.fromisoformat(r["due"]).date(),
                              r["state"], r.get("owner", ""), r.get("severity", "minor"),
                              r.get("linked_batch", ""), r.get("linked_system", "")))
    return out


def overdue(records: list[Record], today: date) -> list[Record]:
    return sorted((r for r in records if r.overdue_days(today) > 0),
                  key=lambda r: -r.overdue_days(today))


def without_capa(records: list[Record]) -> list[Record]:
    """A critical or major deviation with no CAPA linked to the same batch or system."""
    capas = [r for r in records if r.kind == "capa"]
    out = []
    for d in records:
        if d.kind != "deviation" or d.severity == "minor":
            continue
        if not any(c.linked_batch == d.linked_batch and d.linked_batch for c in capas) and \
           not any(c.linked_system == d.linked_system and d.linked_system for c in capas):
            out.append(d)
    return out


def summary(records: list[Record], today: date) -> dict:
    openr = [r for r in records if r.is_open]
    late = overdue(records, today)
    by_kind = {k: sum(1 for r in openr if r.kind == k) for k in sorted(KINDS)}
    ages = [r.age_days(today) for r in openr]
    return {"total": len(records), "open": len(openr), "by_kind": by_kind,
            "overdue": len(late), "worst_overdue_days": late[0].overdue_days(today) if late else 0,
            "median_age_days": sorted(ages)[len(ages) // 2] if ages else 0,
            "missing_capa": [r.id for r in without_capa(records)],
            "on_time_%": round(100 * (1 - len(late) / len(openr)), 1) if openr else 100.0}
