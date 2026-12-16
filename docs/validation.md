# Computerised system validation and the traceability matrix

Before an automated system may be used in GMP production it has to be shown to do what it was
specified to do. The evidence is a chain:

```
URS  (what the user needs)
 └── FS   (what the system does about it)
      └── TC   (the test that proves it, executed, with a result and a tester)
```

`csv_trace.py` loads that chain and reports where it breaks:

| Gap | Severity | Why it matters |
|---|---|---|
| requirement with no specification | critical if high risk, else major | nobody designed for it |
| specification with no test case | critical | untested function in a GMP system |
| test case not executed | critical | the protocol is not complete |
| test case failed | critical | needs a deviation and a retest before closure |
| orphan test (traces to nothing) | major | effort spent outside the scope, and a reviewer's question |
| executed test with no tester or date | major | the result is not attributable |
| requirement with no risk classification | minor | risk drives test depth |

Coverage is reported as four percentages — requirements specified, specifications tested, tests
executed, tests passed — and a single `qualified` flag that is false while any critical gap is
open. In the demonstration matrix the system is **not** qualified: two specifications have no
test, one test failed and one was never executed.

## Generating the protocol instead of writing it

`docs.oq_protocol` builds the OQ test cases from the recipe: one test that the phase completes
within its duration window, two per critical parameter (drive it past the high limit and confirm
the hold; record it at setpoint and confirm the unit and limits), and one per signed phase
(attempt to complete without the signature). For the production recipe that is 31 test cases
that cannot drift from the recipe, because they are generated from it.
