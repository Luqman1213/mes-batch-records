"""CLI.

    python -m mesbatch recipe [production|cleaning]   validate a recipe against the equipment
    python -m mesbatch review B2026-311               review a batch record by exception
    python -m mesbatch integrity B2026-312            ALCOA+ / Part 11 checks only
    python -m mesbatch csv                            validation traceability matrix
    python -m mesbatch register                       deviations, CAPAs and change controls
    python -m mesbatch docs                           generate FS, OQ protocol and review reports
    python -m mesbatch all                            everything
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mesbatch import csv_trace, deviations, docs            # noqa: E402
from mesbatch.dataintegrity import check                    # noqa: E402
from mesbatch.ebr import load_batch_record                  # noqa: E402
from mesbatch.recipe import load_recipe, validate           # noqa: E402
from mesbatch.review import disposition, review             # noqa: E402

DATA = ROOT / "data"
BUILD = ROOT / "build"
TODAY = date(2026, 12, 16)
MODULES = {
    "BR2001": ["DOSE", "HEAT", "HOLD", "AGITATE", "COOL", "TRANSFER",
               "PRE_RINSE", "CIP_WASH", "FINAL_RINSE", "DRAIN"],
    "CF3010": ["TRANSFER", "DRAIN"],
}


def _recipe(kind: str = "production"):
    return load_recipe(DATA / f"recipe_{kind}.csv")


def _record(batch_id: str):
    return load_batch_record(DATA / f"ebr_{batch_id}.csv", DATA / f"audit_{batch_id}.csv")


def cmd_recipe(kind: str = "production") -> int:
    r = _recipe(kind)
    lo, hi = r.duration_min
    print(f"{r.name}  [{r.recipe_id} v{r.version}, {r.recipe_type}]")
    print(f"  {len(r.phases)} phases on {r.unit}, "
          f"{sum(len(p.cpps) for p in r.phases)} critical parameters, "
          f"{lo / 60:.1f}-{hi / 60:.1f} h")
    findings = validate(r, MODULES)
    for f in findings:
        print(f"  finding: {f}")
    print(f"  {len(findings)} finding(s)")
    return 1 if findings else 0


def cmd_integrity(batch_id: str) -> int:
    findings = check(_record(batch_id), _recipe())
    print(f"Data integrity (ALCOA+ / 21 CFR Part 11) for {batch_id}: {len(findings)} finding(s)")
    for f in findings:
        print(f"  {f}")
    return 1 if any(f.severity == "critical" for f in findings) else 0


def cmd_review(batch_id: str) -> int:
    br, r = _record(batch_id), _recipe()
    ex = review(br, r)
    print(f"Batch {batch_id}: {disposition(ex)}")
    for e in ex:
        print(f"  {e}")
    return 1 if any(e.severity == "critical" for e in ex) else 0


def cmd_csv() -> int:
    m = csv_trace.load_matrix(DATA / "validation_matrix.csv")
    c = csv_trace.coverage(m)
    print("Computerised system validation")
    print(f"  {c['urs']} requirements, {c['fs']} specifications, {c['tc']} test cases")
    print(f"  URS with a specification  {c['urs_specified_%']}%")
    print(f"  FS with a test case       {c['fs_tested_%']}%")
    print(f"  tests executed            {c['tc_executed_%']}%")
    print(f"  tests passed              {c['tc_passed_%']}%")
    print(f"  qualified                 {'yes' if c['qualified'] else 'no'}")
    g = csv_trace.gaps(m)
    for x in g:
        print(f"  {x}")
    return 1 if any(x.severity == "critical" for x in g) else 0


def cmd_register() -> int:
    recs = deviations.load_register(DATA / "deviation_register.csv")
    s = deviations.summary(recs, TODAY)
    print(f"Deviation / CAPA / change-control register as at {TODAY}")
    print(f"  {s['total']} records, {s['open']} open  {s['by_kind']}")
    print(f"  overdue {s['overdue']} (worst {s['worst_overdue_days']} days), "
          f"on time {s['on_time_%']}%, median age {s['median_age_days']} days")
    for r in deviations.overdue(recs, TODAY):
        print(f"  overdue {r.overdue_days(TODAY):>3}d  {r.id:<15} {r.severity:<8} {r.title}")
    if s["missing_capa"]:
        print(f"  deviations without a linked CAPA: {', '.join(s['missing_capa'])}")
    return 0


def cmd_docs() -> int:
    BUILD.mkdir(exist_ok=True)
    m = csv_trace.load_matrix(DATA / "validation_matrix.csv")
    reg = deviations.load_register(DATA / "deviation_register.csv")
    for kind in ("production", "cleaning"):
        r = _recipe(kind)
        (BUILD / f"FS_{r.recipe_id}.html").write_text(docs.functional_specification(r), encoding="utf-8")
        (BUILD / f"OQ_{r.recipe_id}.html").write_text(docs.oq_protocol(r), encoding="utf-8")
        print(f"wrote build/FS_{r.recipe_id}.html and build/OQ_{r.recipe_id}.html")
    prod = _recipe()
    for bid in ("B2026-310", "B2026-311", "B2026-312"):
        br = _record(bid)
        html = docs.review_report(br, prod, review(br, prod), m, reg, TODAY)
        (BUILD / f"review_{bid}.html").write_text(html, encoding="utf-8")
        print(f"wrote build/review_{bid}.html  ({disposition(review(br, prod))})")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="mesbatch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("recipe")
    p.add_argument("kind", nargs="?", default="production", choices=["production", "cleaning"])
    for name in ("review", "integrity"):
        q = sub.add_parser(name)
        q.add_argument("batch", nargs="?", default="B2026-311")
    sub.add_parser("csv")
    sub.add_parser("register")
    sub.add_parser("docs")
    sub.add_parser("all")
    a = ap.parse_args(argv)

    if a.cmd == "all":
        for kind in ("production", "cleaning"):
            print(f"\n=== RECIPE {kind.upper()} " + "=" * (48 - len(kind)))
            cmd_recipe(kind)
        print("\n=== VALIDATION " + "=" * 48)
        cmd_csv()
        print("\n=== REGISTER " + "=" * 50)
        cmd_register()
        for bid in ("B2026-310", "B2026-311", "B2026-312"):
            print(f"\n=== REVIEW {bid} " + "=" * 44)
            cmd_review(bid)
        print("\n=== DOCUMENTS " + "=" * 49)
        cmd_docs()
        return 0
    return {"recipe": lambda: cmd_recipe(a.kind), "review": lambda: cmd_review(a.batch),
            "integrity": lambda: cmd_integrity(a.batch), "csv": cmd_csv,
            "register": cmd_register, "docs": cmd_docs}[a.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
