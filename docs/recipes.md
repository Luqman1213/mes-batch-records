# Recipes: production and cleaning

The recipe export is flattened the way a control system presents it once you leave the editor:
a `HEADER` row, one `PHASE` row per equipment phase and one `PARAM` row per phase parameter.
Reading that export is deliberate — a recipe maintained twice, once in the system and once in a
document, is a recipe that will disagree with itself after the next change control.

## What validation checks

* phase order is a gap-free sequence, with no duplicate phase ids
* every phase runs on a unit that exists and offers that phase class
* duration windows are real ranges
* every phase has at least one critical process parameter
* limits contain the setpoint, critical parameters carry an engineering unit, every parameter is
  mapped to an equipment module
* a cleaning recipe contains a `CIP_WASH` and a `FINAL_RINSE`, and ends with a `DRAIN`

The last rule is the one that is specific rather than generic: a CIP recipe that does not drain
leaves rinse water in the vessel, and the next batch starts diluted.

## Critical and non-critical parameters

A parameter marked critical is enforced and reviewed at release; an excursion is critical. A
non-critical parameter is recorded but an excursion is only major. The distinction is in the
recipe, not in the review code, which is where a process engineer can change it.
