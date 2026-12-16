import pytest

from mesbatch.ebr import EBRError, load_batch_record
from tests.conftest import DATA


def test_record_loads_with_executions_entries_signatures_audit(record):
    br = record("B2026-310")
    assert br.batch_id == "B2026-310" and br.recipe_id == "RCP-API-4500"
    assert len(br.executions) == 6
    assert br.execution("PH-030").duration_min == 215.0
    assert [e.value for e in br.entries_for("PH-020", "temperature")] == ["85.2"]
    assert br.entries_for("PH-020", "temperature")[0].numeric == 85.2
    assert {s.meaning for s in br.signatures_for("PH-030")} == {"performed", "verified"}
    assert br.audit and br.audit == sorted(br.audit, key=lambda a: a.timestamp)


def test_started_and_completed(record):
    br = record("B2026-310")
    assert br.started < br.completed
    assert (br.completed - br.started).total_seconds() / 3600 > 5


def test_unknown_signature_meaning_is_rejected(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("record,batch_id,recipe_id,recipe_version,phase_id,started,completed,status,"
                 "user,meaning,signed\n"
                 "HEADER,B1,R1,1,,,,,,,\n"
                 "PHASE,,,,PH-1,2026-01-01 00:00:00,2026-01-01 01:00:00,complete,,,\n"
                 "SIGN,,,,PH-1,,,,u1,witnessed,2026-01-01 01:05:00\n")
    with pytest.raises(EBRError, match="signature meaning"):
        load_batch_record(p)


def test_record_without_phases_is_rejected(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("record,batch_id,recipe_id,recipe_version\nHEADER,B1,R1,1\n")
    with pytest.raises(EBRError, match="no executed phases"):
        load_batch_record(p)


def test_unknown_audit_action_is_rejected(tmp_path):
    e = tmp_path / "e.csv"
    e.write_text("record,batch_id,recipe_id,recipe_version,phase_id,started,completed,status\n"
                 "HEADER,B1,R1,1,,,,\n"
                 "PHASE,,,,PH-1,2026-01-01 00:00:00,2026-01-01 01:00:00,complete\n")
    a = tmp_path / "a.csv"
    a.write_text("timestamp,batch_id,user,action,target\n2026-01-01 00:30:00,B1,u1,tamper,PH-1\n")
    with pytest.raises(EBRError, match="unknown audit action"):
        load_batch_record(e, a)
