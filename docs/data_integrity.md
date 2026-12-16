# Data integrity: ALCOA+ and 21 CFR Part 11

A batch can be made correctly and still fail release, because the record of how it was made is
not defensible. These are the checks an inspector applies, implemented in `dataintegrity.py`.

| Principle | What it means | What is checked here |
|---|---|---|
| **Attributable** | every entry is traceable to a person or system | manual entries without a user id, audit events without a user, phases executed with no operator |
| **Legible** | readable and permanent | out of scope for a CSV demonstrator |
| **Contemporaneous** | recorded when the work happened | entries made more than 30 minutes after the phase ended, or before it started |
| **Original** | the first record, with changes traceable | modifications without a reason, modifications without the previous value, any change made after the phase was signed |
| **Accurate** | correct values in the correct units | non-numeric values for numeric parameters, a value recorded in a different engineering unit than the recipe specifies |
| **Complete** | nothing missing | a recipe phase absent from the record, a phase marked complete with no completion time, a critical parameter with no recorded value, a missing signature, performed and verified by the same person |

## The four-eyes check

Where a recipe phase requires `operator+supervisor`, the record must carry a *performed*
signature and a *verified* signature **from two different users**. The demonstration batch
`B2026-312` has both signed by `a.imboden`, which the tool reports as critical. It is the kind
of finding that is invisible when a human reads 60 pages and obvious when a machine reads the
same 60 pages.

## Severity and what follows

Critical findings block release. Major findings require a deviation report. The review report
lists both alongside the process exceptions, so the person doing the release sees one list
rather than two systems.

The point of putting these checks in code is not that they are clever — each one is a few lines
— but that they run on every batch, identically, in under a second.
