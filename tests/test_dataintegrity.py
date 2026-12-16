from datetime import timedelta

from mesbatch.dataintegrity import (accurate, attributable, check, complete, contemporaneous,
                                    original)


def test_a_clean_record_has_no_findings(record, recipe):
    assert check(record("B2026-310"), recipe) == []


def test_attributable_catches_missing_user_and_operator(record, recipe):
    f = attributable(record("B2026-312"))
    assert any(x.severity == "critical" and "no user id" in x.detail for x in f)
    assert any(x.target == "PH-050" and "no operator" in x.detail for x in f)


def test_contemporaneous_catches_the_late_entry(record):
    f = contemporaneous(record("B2026-312"))
    assert any("95 min after the phase ended" in x.detail for x in f)


def test_contemporaneous_limit_is_configurable(record):
    assert contemporaneous(record("B2026-312"), limit_min=600) == [] or all(
        "after the phase ended" not in x.detail
        for x in contemporaneous(record("B2026-312"), limit_min=600))


def test_original_catches_the_unexplained_post_signature_edit(record):
    f = original(record("B2026-312"))
    assert any("no reason recorded" in x.detail for x in f)
    assert any("after the phase was signed" in x.detail for x in f)
    assert all(x.severity == "critical" for x in f if "after the phase was signed" in x.detail)


def test_four_eyes_violation_is_critical(record, recipe):
    f = complete(record("B2026-312"), recipe)
    assert any("four-eyes principle not met" in x.detail and x.severity == "critical" for x in f)


def test_four_eyes_holds_on_a_good_record(record, recipe):
    assert not any("four-eyes" in x.detail for x in complete(record("B2026-310"), recipe))


def test_accurate_catches_a_wrong_engineering_unit(record, recipe):
    br = record("B2026-310")
    br.entries_for("PH-030", "temperature")[0].unit = "degF"
    f = accurate(br, recipe)
    assert any("recorded in degF" in x.detail and x.severity == "critical" for x in f)


def test_complete_catches_a_missing_cpp_value(record, recipe):
    br = record("B2026-310")
    br.entries = [e for e in br.entries if not (e.phase_id == "PH-040" and e.name == "agitation")]
    assert any("no recorded value for a critical process parameter" in x.detail
               for x in complete(br, recipe))


def test_complete_catches_a_missing_signature(record, recipe):
    br = record("B2026-310")
    br.signatures = [s for s in br.signatures if s.phase_id != "PH-030"]
    f = complete(br, recipe)
    assert any("missing 'performed' signature" in x.detail for x in f)
    assert any("missing 'verified' signature" in x.detail for x in f)


def test_entry_before_the_phase_started_is_critical(record, recipe):
    br = record("B2026-310")
    e = br.entries_for("PH-020", "temperature")[0]
    e.recorded = br.execution("PH-020").started - timedelta(minutes=30)
    assert any("recorded before the phase started" in x.detail and x.severity == "critical"
               for x in contemporaneous(br))


def test_findings_are_deduplicated_and_sorted(record, recipe):
    f = check(record("B2026-312"), recipe)
    assert f == sorted(f, key=lambda x: ({"critical": 0, "major": 1, "minor": 2}[x.severity],
                                         x.principle, x.target))
    assert len({(x.principle, x.target, x.detail) for x in f}) == len(f)
