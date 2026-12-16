from pathlib import Path

from mesbatch import csv_trace, deviations, docs
from mesbatch.__main__ import main
from mesbatch.review import review
from tests.conftest import DATA, TODAY


def test_functional_specification_covers_every_phase_and_parameter(recipe):
    html = docs.functional_specification(recipe)
    assert html.startswith("<!DOCTYPE html>") and html.rstrip().endswith("</html>")
    for ph in recipe.phases:
        assert ph.phase_id in html and ph.phase_class in html
        for p in ph.parameters:
            assert p.name in html and p.module in html
    assert "Functional Specification" in html
    assert "http://" not in html and "https://" not in html      # self-contained


def test_oq_protocol_has_a_test_per_phase_and_per_cpp(recipe):
    html = docs.oq_protocol(recipe)
    expected = sum(1 + 2 * len(p.cpps) + (1 if p.signature != "none" else 0) for p in recipe.phases)
    assert html.count("<tr><td>OQ-") == expected
    assert "Acceptance criterion" in html
    assert "beyond its high limit" in html and "without the" in html


def test_cleaning_recipe_also_produces_documents(cip):
    assert "clean-in-place" in docs.functional_specification(cip)
    assert "CIP_WASH" in docs.oq_protocol(cip)


def test_review_report_contains_audit_trail_validation_and_register(record, recipe):
    br = record("B2026-312")
    m = csv_trace.load_matrix(DATA / "validation_matrix.csv")
    reg = deviations.load_register(DATA / "deviation_register.csv")
    html = docs.review_report(br, recipe, review(br, recipe), m, reg, TODAY)
    assert "REJECT" in html
    assert "Audit trail" in html and "m.schnyder" in html
    assert "Validation status" in html and "FS-04" in html
    assert "DEV-2026-114" in html and "CAPA-2026-042" in html
    assert "four-eyes" in html


def test_release_report_states_no_exceptions(record, recipe):
    br = record("B2026-310")
    html = docs.review_report(br, recipe, review(br, recipe))
    assert "RELEASE" in html and "No exceptions" in html


def test_cli(capsys):
    assert main(["recipe"]) == 0
    assert "0 finding(s)" in capsys.readouterr().out
    assert main(["recipe", "cleaning"]) == 0
    capsys.readouterr()
    assert main(["csv"]) == 1                     # open critical gaps
    assert "qualified                 no" in capsys.readouterr().out
    assert main(["register"]) == 0
    assert "overdue" in capsys.readouterr().out
    assert main(["review", "B2026-310"]) == 0
    assert main(["review", "B2026-311"]) == 1
    assert main(["integrity", "B2026-312"]) == 1
    assert "four-eyes" in capsys.readouterr().out
    assert main(["docs"]) == 0
    for f in ("FS_RCP-API-4500", "OQ_RCP-API-4500", "FS_CIP-BR2001", "review_B2026-311"):
        assert Path(f"build/{f}.html").exists()
