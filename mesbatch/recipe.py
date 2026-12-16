"""S88 recipes as a DCS exports them: production and cleaning (CIP), with phase parameters.

The export format here mirrors how a DeltaV or Syncade recipe looks once flattened: a header,
one row per phase, and one row per phase parameter with its limits and the module that owns it.
Reading the real system's export rather than a hand-maintained spreadsheet is the only way the
documentation stays true after the twentieth change control.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

RECIPE_TYPES = {"production", "cleaning"}


class RecipeError(ValueError):
    pass


@dataclass(frozen=True)
class PhaseParameter:
    name: str
    module: str              # equipment module that owns it, e.g. BR2001_TEMP
    setpoint: float
    low: float
    high: float
    unit: str
    critical: bool           # a CPP needs limits, a non-critical parameter does not

    def contains(self, v: float) -> bool:
        return self.low <= v <= self.high


@dataclass
class Phase:
    order: int
    phase_id: str
    phase_class: str         # DOSE, HEAT, HOLD, AGITATE, RINSE, CIP_WASH, DRAIN ...
    unit: str
    operation: str
    duration_min: tuple[float, float]
    parameters: list[PhaseParameter] = field(default_factory=list)
    signature: str = ""      # none | operator | operator+supervisor

    def parameter(self, name: str) -> PhaseParameter | None:
        return next((p for p in self.parameters if p.name == name), None)

    @property
    def cpps(self) -> list[PhaseParameter]:
        return [p for p in self.parameters if p.critical]


@dataclass
class Recipe:
    recipe_id: str
    name: str
    version: str
    recipe_type: str
    product: str
    unit: str
    phases: list[Phase] = field(default_factory=list)

    def phase(self, phase_id: str) -> Phase | None:
        return next((p for p in self.phases if p.phase_id == phase_id), None)

    @property
    def duration_min(self) -> tuple[float, float]:
        return (sum(p.duration_min[0] for p in self.phases),
                sum(p.duration_min[1] for p in self.phases))


def _rows(path: Path) -> list[dict]:
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        return [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
                for r in csv.DictReader(f)]


def load_recipe(path: Path) -> Recipe:
    """Read a flattened recipe export: header row, PHASE rows and PARAM rows."""
    rows = _rows(path)
    header = next((r for r in rows if r.get("record") == "HEADER"), None)
    if header is None:
        raise RecipeError(f"{Path(path).name}: no HEADER row")
    rtype = header["recipe_type"].lower()
    if rtype not in RECIPE_TYPES:
        raise RecipeError(f"{Path(path).name}: recipe_type '{rtype}' is not one of {sorted(RECIPE_TYPES)}")
    recipe = Recipe(header["recipe_id"], header["name"], header["version"], rtype,
                    header.get("product", ""), header.get("unit", ""))
    phases: dict[str, Phase] = {}
    for r in rows:
        if r.get("record") != "PHASE":
            continue
        try:
            ph = Phase(int(r["order"]), r["phase_id"], r["phase_class"],
                       r.get("unit") or recipe.unit, r.get("operation", ""),
                       (float(r["dur_min_low"]), float(r["dur_min_high"])),
                       signature=r.get("signature", "none"))
        except (KeyError, ValueError) as e:
            raise RecipeError(f"{Path(path).name}: bad PHASE row {r.get('phase_id')}: {e}") from e
        phases[ph.phase_id] = ph
        recipe.phases.append(ph)
    for r in rows:
        if r.get("record") != "PARAM":
            continue
        ph = phases.get(r["phase_id"])
        if ph is None:
            raise RecipeError(f"{Path(path).name}: parameter {r.get('name')} refers to unknown "
                              f"phase {r['phase_id']}")
        ph.parameters.append(PhaseParameter(
            r["name"], r.get("module", ""), float(r["setpoint"]), float(r["low"]), float(r["high"]),
            r.get("unit_eng", ""), r.get("critical", "").lower() in ("y", "yes", "true", "1")))
    recipe.phases.sort(key=lambda p: p.order)
    return recipe


def validate(recipe: Recipe, modules: dict[str, list[str]]) -> list[str]:
    """Check the recipe against the equipment modules that must execute it."""
    findings: list[str] = []
    if not recipe.phases:
        findings.append("recipe contains no phases")
    if [p.order for p in recipe.phases] != list(range(1, len(recipe.phases) + 1)):
        findings.append("phase order is not a gap-free sequence starting at 1")
    seen = set()
    for ph in recipe.phases:
        if ph.phase_id in seen:
            findings.append(f"{ph.phase_id}: duplicate phase id")
        seen.add(ph.phase_id)
        if ph.unit not in modules:
            findings.append(f"{ph.phase_id}: unit {ph.unit} is not in the equipment register")
        elif ph.phase_class not in modules[ph.unit]:
            findings.append(f"{ph.phase_id}: {ph.unit} has no phase class '{ph.phase_class}'")
        lo, hi = ph.duration_min
        if lo <= 0 or hi <= lo:
            findings.append(f"{ph.phase_id}: duration window {lo}-{hi} min is not a valid range")
        if not ph.cpps:
            findings.append(f"{ph.phase_id}: no critical process parameter defined")
        for p in ph.parameters:
            if p.low >= p.high:
                findings.append(f"{ph.phase_id}.{p.name}: low limit is not below high limit")
            elif not p.contains(p.setpoint):
                findings.append(f"{ph.phase_id}.{p.name}: setpoint {p.setpoint} is outside "
                                f"{p.low}-{p.high} {p.unit}")
            if p.critical and not p.unit:
                findings.append(f"{ph.phase_id}.{p.name}: critical parameter without engineering unit")
            if not p.module:
                findings.append(f"{ph.phase_id}.{p.name}: not mapped to an equipment module")
    if recipe.recipe_type == "cleaning":
        classes = [p.phase_class for p in recipe.phases]
        for required in ("CIP_WASH", "FINAL_RINSE"):
            if required not in classes:
                findings.append(f"cleaning recipe has no {required} phase")
        if "FINAL_RINSE" in classes and classes[-1] != "DRAIN":
            findings.append("cleaning recipe does not end with a DRAIN phase")
    return findings
