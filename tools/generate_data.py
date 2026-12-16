"""Write the demonstration data: two recipes, three batch records with audit trails,
a validation traceability matrix and a deviation register. Deterministic."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data"

PROD_PHASES = [
    # order, id, class, operation, dur_low, dur_high, signature
    (1, "PH-010", "DOSE", "Charge", 20, 40, "operator"),
    (2, "PH-020", "HEAT", "Charge", 30, 60, "none"),
    (3, "PH-030", "HOLD", "Reaction", 180, 260, "operator+supervisor"),
    (4, "PH-040", "AGITATE", "Reaction", 45, 90, "none"),
    (5, "PH-050", "COOL", "Workup", 40, 80, "none"),
    (6, "PH-060", "TRANSFER", "Workup", 30, 60, "operator+supervisor"),
]
PROD_PARAMS = {
    "PH-010": [("charge_mass", "BR2001_WEIGHT", 1400, 1330, 1470, "kg", "y"),
               ("dose_rate", "BR2001_FIC105", 60, 40, 80, "kg/h", "n")],
    "PH-020": [("temperature", "BR2001_TIC101", 85, 82, 88, "degC", "y")],
    "PH-030": [("temperature", "BR2001_TIC101", 85, 83, 87, "degC", "y"),
               ("pressure", "BR2001_PIC106", 1.2, 1.0, 1.6, "barg", "y"),
               ("ph", "BR2001_AIC102", 7.0, 6.8, 7.2, "pH", "y")],
    "PH-040": [("agitation", "BR2001_SIC104", 120, 100, 150, "rpm", "y")],
    "PH-050": [("temperature", "BR2001_TIC101", 20, 15, 25, "degC", "y")],
    "PH-060": [("transfer_mass", "BR2001_WEIGHT", 1350, 1250, 1450, "kg", "y")],
}
CIP_PHASES = [
    (1, "CIP-010", "PRE_RINSE", "Cleaning", 10, 20, "none"),
    (2, "CIP-020", "CIP_WASH", "Cleaning", 25, 45, "operator"),
    (3, "CIP-030", "FINAL_RINSE", "Cleaning", 15, 30, "operator+supervisor"),
    (4, "CIP-040", "DRAIN", "Cleaning", 5, 15, "none"),
]
CIP_PARAMS = {
    "CIP-010": [("rinse_temperature", "BR2001_TIC101", 45, 40, 55, "degC", "y")],
    "CIP-020": [("wash_temperature", "BR2001_TIC101", 75, 70, 80, "degC", "y"),
                ("caustic_conc", "BR2001_CIC110", 1.5, 1.2, 1.8, "%", "y")],
    "CIP-030": [("conductivity", "BR2001_CIC110", 5.0, 0.0, 10.0, "uS/cm", "y")],
    "CIP-040": [("residual_volume", "BR2001_WEIGHT", 0.0, 0.0, 5.0, "kg", "y")],
}


def write_recipe(path: Path, header: dict, phases, params) -> None:
    cols = ["record", "recipe_id", "name", "version", "recipe_type", "product", "unit",
            "order", "phase_id", "phase_class", "operation", "dur_min_low", "dur_min_high",
            "signature", "module", "setpoint", "low", "high", "unit_eng", "critical"]
    rows = [{"record": "HEADER", **header}]
    for o, pid, cls, op, lo, hi, sig in phases:
        rows.append({"record": "PHASE", "order": o, "phase_id": pid, "phase_class": cls,
                     "operation": op, "dur_min_low": lo, "dur_min_high": hi,
                     "unit": header["unit"], "signature": sig})
    for pid, plist in params.items():
        for name, module, sp, lo, hi, eu, crit in plist:
            rows.append({"record": "PARAM", "phase_id": pid, "name": name, "module": module,
                         "setpoint": sp, "low": lo, "high": hi, "unit_eng": eu, "critical": crit})
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def write_record(path: Path, audit_path: Path, batch_id: str, start: datetime, variant: str) -> None:
    cols = ["record", "batch_id", "recipe_id", "recipe_version", "product", "unit",
            "phase_id", "started", "completed", "status", "operator",
            "name", "value", "unit_eng", "recorded", "source", "user",
            "role", "meaning", "signed"]
    rows = [{"record": "HEADER", "batch_id": batch_id, "recipe_id": "RCP-API-4500",
             "recipe_version": "5.1", "product": "API-Z4", "unit": "BR2001"}]
    audit = []
    t = start
    nominal = {"PH-010": 30, "PH-020": 45, "PH-030": 215, "PH-040": 65, "PH-050": 58, "PH-060": 42}
    values = {"PH-010": [("charge_mass", 1402.4, "kg"), ("dose_rate", 61.0, "kg/h")],
              "PH-020": [("temperature", 85.2, "degC")],
              "PH-030": [("temperature", 85.1, "degC"), ("pressure", 1.21, "barg"),
                         ("ph", 7.01, "pH")],
              "PH-040": [("agitation", 121.0, "rpm")],
              "PH-050": [("temperature", 19.6, "degC")],
              "PH-060": [("transfer_mass", 1348.0, "kg")]}
    if variant == "excursion":
        values["PH-030"] = [("temperature", 88.4, "degC"), ("pressure", 1.22, "barg"),
                            ("ph", 7.02, "pH")]
        nominal["PH-030"] = 268                                  # also overruns the window
    if variant == "integrity":
        nominal["PH-040"] = 70

    for o, pid, cls, op, lo, hi, sig in PROD_PHASES:
        dur = nominal[pid]
        started, completed = t, t + timedelta(minutes=dur)
        status = "complete"
        operator = "a.imboden"
        if variant == "integrity" and pid == "PH-050":
            operator = ""                                        # attributable finding
        rows.append({"record": "PHASE", "phase_id": pid, "started": started.isoformat(sep=" "),
                     "completed": completed.isoformat(sep=" "), "status": status,
                     "operator": operator})
        for name, val, eu in values[pid]:
            rec = completed - timedelta(minutes=1)
            source, user = "dcs", "dcs"
            if variant == "integrity" and pid == "PH-060":
                rec = completed + timedelta(minutes=95)          # contemporaneous finding
                source, user = "operator", ""                    # attributable finding
            rows.append({"record": "ENTRY", "phase_id": pid, "name": name, "value": val,
                         "unit_eng": eu, "recorded": rec.isoformat(sep=" "),
                         "source": source, "user": user})
        if sig != "none":
            signed = completed + timedelta(minutes=3)
            rows.append({"record": "SIGN", "phase_id": pid, "user": "a.imboden",
                         "role": "operator", "meaning": "performed",
                         "signed": signed.isoformat(sep=" ")})
            if "supervisor" in sig:
                verifier = "a.imboden" if (variant == "integrity" and pid == "PH-030") else "r.zengaffinen"
                rows.append({"record": "SIGN", "phase_id": pid, "user": verifier,
                             "role": "supervisor", "meaning": "verified",
                             "signed": (signed + timedelta(minutes=6)).isoformat(sep=" ")})
            audit.append((signed, "a.imboden", "sign", f"{pid}", "", "performed", ""))
        audit.append((started, "dcs", "start", pid, "", "", ""))
        audit.append((completed, "dcs", "complete", pid, "", "", ""))
        t = completed + timedelta(minutes=2)

    if variant == "integrity":
        # a value edited after the phase was signed, with no reason given
        edit_at = start + timedelta(hours=9)
        audit.append((edit_at, "m.schnyder", "modify", "PH-030/temperature", "85.1", "85.0", ""))
    if variant == "excursion":
        audit.append((start + timedelta(hours=7), "r.zengaffinen", "comment", "PH-030",
                      "", "", "temperature excursion during hold, deviation DEV-2026-114 raised"))

    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    with audit_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["timestamp", "batch_id", "user", "action", "target", "old_value",
                    "new_value", "reason"])
        for ts, user, action, target, old, new, reason in sorted(audit):
            w.writerow([ts.isoformat(sep=" "), batch_id, user, action, target, old, new, reason])


MATRIX = [
    ("URS-01", "URS", "The system shall execute the production recipe phase by phase", "", "high", "", "", ""),
    ("URS-02", "URS", "The system shall enforce critical process parameter limits", "", "high", "", "", ""),
    ("URS-03", "URS", "The system shall require electronic signatures on defined phases", "", "high", "", "", ""),
    ("URS-04", "URS", "The system shall maintain an audit trail of all record changes", "", "high", "", "", ""),
    ("URS-05", "URS", "The system shall support cleaning recipes with release by conductivity", "", "medium", "", "", ""),
    ("URS-06", "URS", "The system shall export batch data to the historian", "", "low", "", "", ""),
    ("FS-01", "FS", "Phase sequencing and state model", "URS-01", "", "", "", ""),
    ("FS-02", "FS", "Parameter limit checking and hold on excursion", "URS-02", "", "", "", ""),
    ("FS-03", "FS", "Electronic signature prompt and four-eyes verification", "URS-03", "", "", "", ""),
    ("FS-04", "FS", "Audit trail capture with reason for change", "URS-04", "", "", "", ""),
    ("FS-05", "FS", "CIP recipe execution and final rinse release", "URS-05", "", "", "", ""),
    ("TC-01", "TC", "Execute all phases in order", "FS-01", "", "pass", "s.bittel", "2026-11-18"),
    ("TC-02", "TC", "Abort and resume a phase", "FS-01", "", "pass", "s.bittel", "2026-11-18"),
    ("TC-03", "TC", "Drive temperature above the high limit", "FS-02", "", "pass", "s.bittel", "2026-11-19"),
    ("TC-04", "TC", "Drive pressure below the low limit", "FS-02", "", "fail", "s.bittel", "2026-11-19"),
    ("TC-05", "TC", "Sign a phase as operator", "FS-03", "", "pass", "k.ruppen", "2026-11-20"),
    ("TC-06", "TC", "Verify with the same user id", "FS-03", "", "not executed", "", ""),
    ("TC-99", "TC", "Legacy report printout", "", "", "pass", "k.ruppen", "2026-11-20"),
]

REGISTER = [
    ("DEV-2026-114", "deviation", "Temperature excursion during reaction hold", "2026-11-20",
     "2026-12-20", "investigation", "r.zengaffinen", "critical", "B2026-311", "DeltaV"),
    ("DEV-2026-118", "deviation", "Batch record entry made after the phase ended", "2026-11-25",
     "2026-12-25", "open", "m.schnyder", "major", "B2026-312", "MES"),
    ("DEV-2026-121", "deviation", "Label printer offline during transfer", "2026-10-02",
     "2026-11-01", "open", "a.imboden", "minor", "", "MES"),
    ("CAPA-2026-042", "capa", "Add interlock on jacket temperature controller", "2026-11-22",
     "2027-02-20", "implementation", "s.bittel", "critical", "B2026-311", "DeltaV"),
    ("CC-2026-077", "change-control", "Recipe RCP-API-4500 v5.1 to v5.2, tighten hold limits",
     "2026-11-28", "2027-01-27", "open", "s.bittel", "major", "", "DeltaV"),
    ("CC-2026-061", "change-control", "MES server patch level update", "2026-09-15",
     "2026-11-14", "effectiveness-check", "k.ruppen", "minor", "", "MES"),
    ("DEV-2026-099", "deviation", "Operator trained on superseded SOP revision", "2026-08-11",
     "2026-09-10", "closed", "k.ruppen", "major", "", "MES"),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    write_recipe(OUT / "recipe_production.csv",
                 {"recipe_id": "RCP-API-4500", "name": "API-Z4 reaction step 3",
                  "version": "5.1", "recipe_type": "production", "product": "API-Z4",
                  "unit": "BR2001"}, PROD_PHASES, PROD_PARAMS)
    write_recipe(OUT / "recipe_cleaning.csv",
                 {"recipe_id": "CIP-BR2001", "name": "BR2001 clean-in-place",
                  "version": "2.3", "recipe_type": "cleaning", "product": "",
                  "unit": "BR2001"}, CIP_PHASES, CIP_PARAMS)
    base = datetime(2026, 11, 18, 6, 0)
    for i, (bid, variant) in enumerate([("B2026-310", "clean"), ("B2026-311", "excursion"),
                                        ("B2026-312", "integrity")]):
        write_record(OUT / f"ebr_{bid}.csv", OUT / f"audit_{bid}.csv", bid,
                     base + timedelta(days=3 * i), variant)
    with (OUT / "validation_matrix.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "title", "parent", "risk", "result", "executed_by", "executed_on"])
        w.writerows(MATRIX)
    with (OUT / "deviation_register.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "title", "opened", "due", "state", "owner", "severity",
                    "linked_batch", "linked_system"])
        w.writerows(REGISTER)
    print(f"wrote recipes, 3 batch records with audit trails, validation matrix and "
          f"deviation register to {OUT}")


if __name__ == "__main__":
    main()
