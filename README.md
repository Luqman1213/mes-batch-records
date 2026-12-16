# mesbatch — MES / DCS batch-record toolkit for GMP pharmaceutical manufacturing

The paper trail an automation engineer owns around a batch, as working code: S88 **production
and cleaning (CIP) recipes** read from a control-system export, **electronic batch records** and
their audit trail, **ALCOA+ / 21 CFR Part 11** data-integrity checks, **review by exception**,
a **CSV traceability matrix** from user requirement to executed test, a **deviation / CAPA /
change-control register**, and the **GMP documentation generated from the recipe** rather than
retyped from it.

```bash
pip install -r requirements.txt     # standard library only; pytest for the tests
python tools/generate_data.py
python -m mesbatch all
pytest -q                           # 46 tests
```

## What it finds in the demonstration plant

```
=== RECIPE PRODUCTION ==========================================
API-Z4 reaction step 3  [RCP-API-4500 v5.1, production]
  6 phases on BR2001, 8 critical parameters, 5.8-9.8 h — 0 findings

=== VALIDATION =================================================
  6 requirements, 5 specifications, 7 test cases
  URS specified 83.3% | FS tested 60.0% | executed 85.7% | passed 71.4% | qualified: no
  [critical] FS-04: specification has no test case
  [critical] TC-04: test failed (executed by s.bittel)
  [critical] TC-06: test case not executed
  [major]    TC-99: test case traces to no specification (orphan test)

=== REGISTER ===================================================
  7 records, 6 open {capa: 1, change-control: 2, deviation: 3}
  overdue 2 (worst 45 days), on time 66.7%
  deviations without a linked CAPA: DEV-2026-118, DEV-2026-099

=== REVIEW =====================================================
  B2026-310  RELEASE - no exceptions
  B2026-311  REJECT  - critical: temperature recorded 88.4 degC, limits 83-87 degC
                       major:    PH-030 ran 268 min against a window of 180-260 min
  B2026-312  REJECT  - critical: performed and verified by the same user (four-eyes not met)
                       critical: value changed by m.schnyder after the phase was signed
                       critical: modify with no reason recorded
                       critical: manual entry with no user id
                       major:    entry recorded 95 min after the phase ended
```

`B2026-312` is the interesting one: the process was fine. Every parameter was in limits and
every phase ran inside its window. The batch is rejected entirely on the **record** — which is
how data-integrity findings actually arrive.

## The five pieces

**Recipes** (`recipe.py`) — production and cleaning recipes parsed from a flattened DCS export:
header, phases, phase parameters with module, setpoint, limits, engineering unit and a critical
flag. Validation checks phase ordering, that each phase runs on a unit offering that phase
class, duration windows, that limits contain the setpoint, and — for CIP — that a wash and a
final rinse exist and the recipe ends in a drain.

**Electronic batch records** (`ebr.py`) — executed phases with start, end, status and operator;
recorded values with source and user; electronic signatures with meaning (performed / verified /
approved / reviewed); and the audit trail as a separate append-only log.

**Data integrity** (`dataintegrity.py`) — ALCOA+ implemented as checks: attributable,
contemporaneous, original, accurate, complete. Including the four-eyes rule — a phase requiring
`operator+supervisor` signed twice by the same user is a critical finding — and any value
modified *after* the phase was signed. See [docs/data_integrity.md](docs/data_integrity.md).

**Validation** (`csv_trace.py`) — the URS → FS → TC chain, with coverage percentages and the
gaps that keep a system unqualified: untested specifications, failed or unexecuted tests, orphan
tests, unclassified risk. See [docs/validation.md](docs/validation.md).

**Documentation** (`docs.py`) — three self-contained HTML documents generated from the same
source as the running recipe:

* **Functional Specification** — every phase, its parameters, limits, equipment modules and
  required signatures.
* **OQ protocol** — 31 test cases for the production recipe, generated: one per phase that it
  completes in its window, two per critical parameter (drive past the high limit and confirm the
  hold; record at setpoint and confirm unit and limits), one per signed phase (attempt to
  complete without the signature).
* **Batch record review** — exceptions, phase execution with signatures, the full audit trail,
  validation status and the open deviation register, with the disposition at the top.

A document generated from the recipe cannot drift from the system. A document retyped from it
always does, and the drift is what an audit finds.

## Deviations, CAPAs and change controls

`deviations.py` keeps the register with states (open → investigation → implementation →
effectiveness-check → closed), target closure times per record type, ageing and overdue days,
and one cross-check worth automating: a critical or major deviation with no CAPA linked to the
same batch or system.

## Repository

```
mesbatch/
  recipe.py          S88 production and cleaning recipes, parsing and validation
  ebr.py             batch record, entries, signatures, audit trail
  dataintegrity.py   ALCOA+ / 21 CFR Part 11 checks
  review.py          review by exception and the release disposition
  csv_trace.py       URS -> FS -> TC traceability matrix, coverage and gaps
  deviations.py      deviation / CAPA / change-control register
  docs.py            FS, OQ protocol and review report as self-contained HTML
  __main__.py        CLI
tools/               deterministic demonstration data
data/                2 recipes, 3 batch records with audit trails, matrix, register
docs/                recipes, data integrity, validation
tests/               46 tests
```

Python 3.10+, standard library only (pytest to run the tests). CI runs the tests, both recipe
validations, the traceability matrix, the register and all three batch reviews on every push,
and attaches the generated documents as an artifact.

## Scope

This is a demonstrator built on invented data, not a validated system: no real DCS or MES
connection, no qualified installation, no electronic signature infrastructure — the signatures
here are rows in a CSV, not Part 11 signatures. The standards it implements (ISA-88, ALCOA+,
21 CFR Part 11, CSV traceability) are applied as described in the `docs/` folder, which also
records the reasoning behind each threshold.
