"""Computerised system validation: the traceability matrix.

Every user requirement must be covered by a functional specification, every specification by a
test case, and every test case must have been executed with a result. The matrix is what an
inspector asks for first, and the gaps in it are what a project discovers two weeks before
qualification if nobody maintains it.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

RESULTS = {"pass", "fail", "not executed"}


@dataclass
class Item:
    id: str
    kind: str               # URS | FS | TC
    title: str
    parent: str = ""        # FS -> URS, TC -> FS
    risk: str = ""          # high | medium | low (URS only)
    result: str = ""        # TC only
    executed_by: str = ""
    executed_on: str = ""


@dataclass
class Matrix:
    items: dict[str, Item] = field(default_factory=dict)

    def of_kind(self, kind: str) -> list[Item]:
        return [i for i in self.items.values() if i.kind == kind]

    def children(self, parent_id: str) -> list[Item]:
        return [i for i in self.items.values() if i.parent == parent_id]

    def chain(self, urs_id: str) -> list[tuple[Item, Item, Item | None]]:
        rows = []
        for fs in self.children(urs_id):
            tcs = self.children(fs.id)
            rows += [(self.items[urs_id], fs, tc) for tc in tcs] or [(self.items[urs_id], fs, None)]
        return rows


def load_matrix(path: Path) -> Matrix:
    m = Matrix()
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
            item = Item(r["id"], r["kind"].upper(), r["title"], r.get("parent", ""),
                        r.get("risk", "").lower(), r.get("result", "").lower(),
                        r.get("executed_by", ""), r.get("executed_on", ""))
            if item.kind == "TC" and item.result and item.result not in RESULTS:
                raise ValueError(f"{path.name}: test {item.id} has result '{item.result}'")
            m.items[item.id] = item
    return m


@dataclass
class Gap:
    severity: str
    item: str
    detail: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.item}: {self.detail}"


def gaps(m: Matrix) -> list[Gap]:
    out: list[Gap] = []
    for urs in m.of_kind("URS"):
        specs = [i for i in m.children(urs.id) if i.kind == "FS"]
        if not specs:
            sev = "critical" if urs.risk == "high" else "major"
            out.append(Gap(sev, urs.id, f"requirement has no functional specification "
                                        f"(risk {urs.risk or 'unclassified'})"))
        if not urs.risk:
            out.append(Gap("minor", urs.id, "requirement has no risk classification"))
    for fs in m.of_kind("FS"):
        if fs.parent and fs.parent not in m.items:
            out.append(Gap("major", fs.id, f"parent requirement {fs.parent} does not exist"))
        if not fs.parent:
            out.append(Gap("major", fs.id, "specification traces to no user requirement"))
        if not [i for i in m.children(fs.id) if i.kind == "TC"]:
            out.append(Gap("critical", fs.id, "specification has no test case"))
    for tc in m.of_kind("TC"):
        if not tc.parent:
            out.append(Gap("major", tc.id, "test case traces to no specification (orphan test)"))
        if tc.result in ("", "not executed"):
            out.append(Gap("critical", tc.id, "test case not executed"))
        elif tc.result == "fail":
            out.append(Gap("critical", tc.id, f"test failed (executed by {tc.executed_by or '?'})"))
        elif not tc.executed_by or not tc.executed_on:
            out.append(Gap("major", tc.id, "executed test without a tester or a date"))
    order = {"critical": 0, "major": 1, "minor": 2}
    return sorted(out, key=lambda g: (order[g.severity], g.item))


def coverage(m: Matrix) -> dict:
    urs = m.of_kind("URS")
    fs = m.of_kind("FS")
    tc = m.of_kind("TC")
    spec_covered = [u for u in urs if [i for i in m.children(u.id) if i.kind == "FS"]]
    test_covered = [s for s in fs if [i for i in m.children(s.id) if i.kind == "TC"]]
    executed = [t for t in tc if t.result in ("pass", "fail")]
    passed = [t for t in tc if t.result == "pass"]
    pct = lambda a, b: round(100 * len(a) / len(b), 1) if b else 100.0
    return {"urs": len(urs), "fs": len(fs), "tc": len(tc),
            "urs_specified_%": pct(spec_covered, urs),
            "fs_tested_%": pct(test_covered, fs),
            "tc_executed_%": pct(executed, tc),
            "tc_passed_%": pct(passed, tc),
            "qualified": not any(g.severity == "critical" for g in gaps(m))}
