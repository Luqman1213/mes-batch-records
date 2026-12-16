from datetime import date

from mesbatch import csv_trace, deviations
from mesbatch.review import cpp_exceptions, disposition, duration_exceptions, review
from tests.conftest import DATA, TODAY


def test_clean_batch_releases(record, recipe):
    ex = review(record("B2026-310"), recipe)
    assert ex == [] and disposition(ex) == "RELEASE - no exceptions"


def test_excursion_batch_is_rejected(record, recipe):
    br = record("B2026-311")
    ex = review(br, recipe)
    cpp = [e for e in ex if e.kind == "cpp-excursion"]
    assert len(cpp) == 1 and cpp[0].severity == "critical" and cpp[0].phase_id == "PH-030"
    assert "88.4 degC" in cpp[0].detail
    dur = [e for e in ex if e.kind == "phase-duration"]
    assert dur and "268.0 min" in dur[0].detail
    assert disposition(ex).startswith("REJECT")


def test_integrity_batch_is_rejected_on_the_record_not_the_process(record, recipe):
    ex = review(record("B2026-312"), recipe)
    assert cpp_exceptions(record("B2026-312"), recipe) == []
    assert duration_exceptions(record("B2026-312"), recipe) == []
    assert all(e.kind == "data-integrity" for e in ex)
    assert disposition(ex).startswith("REJECT")


def test_non_critical_parameter_excursion_is_only_major(record, recipe):
    br = record("B2026-310")
    br.entries_for("PH-010", "dose_rate")[0].value = "250"
    ex = cpp_exceptions(br, recipe)
    assert len(ex) == 1 and ex[0].severity == "major"


def test_disposition_ladder():
    from mesbatch.review import Exception_
    assert disposition([]).startswith("RELEASE - no")
    assert disposition([Exception_("minor", "x", "P", "d")]).startswith("RELEASE with")
    assert disposition([Exception_("major", "x", "P", "d")]).startswith("HOLD")
    assert disposition([Exception_("critical", "x", "P", "d")]).startswith("REJECT")


# ---------------------------------------------------------------- CSV traceability
def test_matrix_coverage_and_gaps():
    m = csv_trace.load_matrix(DATA / "validation_matrix.csv")
    c = csv_trace.coverage(m)
    assert c["urs"] == 6 and c["fs"] == 5 and c["tc"] == 7
    assert c["qualified"] is False
    g = csv_trace.gaps(m)
    items = {x.item for x in g}
    assert {"FS-04", "FS-05"} <= items          # specifications with no test
    assert "TC-04" in items and "TC-06" in items  # failed test, not executed
    assert "TC-99" in items                      # orphan test
    assert "URS-06" in items                     # requirement with no specification


def test_chain_links_urs_to_test():
    m = csv_trace.load_matrix(DATA / "validation_matrix.csv")
    chain = m.chain("URS-02")
    assert {tc.id for _, _, tc in chain if tc} == {"TC-03", "TC-04"}


def test_fully_covered_matrix_is_qualified(tmp_path):
    p = tmp_path / "m.csv"
    p.write_text("id,kind,title,parent,risk,result,executed_by,executed_on\n"
                 "URS-1,URS,r,,high,,,\n"
                 "FS-1,FS,s,URS-1,,,,\n"
                 "TC-1,TC,t,FS-1,,pass,me,2026-01-01\n")
    m = csv_trace.load_matrix(p)
    assert csv_trace.gaps(m) == []
    assert csv_trace.coverage(m)["qualified"] is True


# ---------------------------------------------------------------- register
def test_register_summary_and_overdue():
    recs = deviations.load_register(DATA / "deviation_register.csv")
    s = deviations.summary(recs, TODAY)
    assert s["total"] == 7 and s["open"] == 6
    assert s["by_kind"] == {"capa": 1, "change-control": 2, "deviation": 3}
    late = deviations.overdue(recs, TODAY)
    assert [r.id for r in late] == ["DEV-2026-121", "CC-2026-061"]
    assert late[0].overdue_days(TODAY) == 45


def test_closed_records_are_never_overdue():
    recs = deviations.load_register(DATA / "deviation_register.csv")
    closed = next(r for r in recs if r.state == "closed")
    assert closed.overdue_days(date(2030, 1, 1)) == 0


def test_major_deviation_without_a_capa_is_flagged():
    recs = deviations.load_register(DATA / "deviation_register.csv")
    missing = {r.id for r in deviations.without_capa(recs)}
    assert "DEV-2026-118" in missing          # major, no CAPA
    assert "DEV-2026-114" not in missing      # critical, CAPA-2026-042 linked
    assert "DEV-2026-121" not in missing      # minor, not required


def test_bad_state_is_rejected(tmp_path):
    p = tmp_path / "r.csv"
    p.write_text("id,kind,title,opened,due,state,owner,severity\n"
                 "D1,deviation,t,2026-01-01,2026-02-01,pending,me,major\n")
    try:
        deviations.load_register(p)
    except deviations.RegisterError as e:
        assert "state 'pending'" in str(e)
    else:
        raise AssertionError("expected RegisterError")
