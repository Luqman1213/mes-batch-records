import csv

import pytest

from mesbatch.recipe import RecipeError, load_recipe, validate
from tests.conftest import DATA, MODULES


def test_production_recipe_parses(recipe):
    assert recipe.recipe_id == "RCP-API-4500" and recipe.recipe_type == "production"
    assert [p.phase_id for p in recipe.phases] == ["PH-010", "PH-020", "PH-030", "PH-040",
                                                   "PH-050", "PH-060"]
    hold = recipe.phase("PH-030")
    assert hold.phase_class == "HOLD" and hold.signature == "operator+supervisor"
    assert {p.name for p in hold.cpps} == {"temperature", "pressure", "ph"}
    assert hold.parameter("temperature").module == "BR2001_TIC101"


def test_non_critical_parameter_is_not_a_cpp(recipe):
    dose = recipe.phase("PH-010")
    assert dose.parameter("dose_rate").critical is False
    assert "dose_rate" not in {p.name for p in dose.cpps}


def test_cleaning_recipe_structure(cip):
    assert cip.recipe_type == "cleaning"
    assert [p.phase_class for p in cip.phases] == ["PRE_RINSE", "CIP_WASH", "FINAL_RINSE", "DRAIN"]


def test_both_shipped_recipes_validate_clean(recipe, cip):
    assert validate(recipe, MODULES) == []
    assert validate(cip, MODULES) == []


def _mutated(tmp_path, fn):
    rows = list(csv.DictReader((DATA / "recipe_production.csv").open(encoding="utf-8-sig")))
    fn(rows)
    p = tmp_path / "r.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return load_recipe(p)


def test_setpoint_outside_limits(tmp_path):
    def break_it(rows):
        for r in rows:
            if r["record"] == "PARAM" and r["phase_id"] == "PH-030" and r["name"] == "temperature":
                r["setpoint"] = "95"
    assert any("setpoint 95.0 is outside" in f
               for f in validate(_mutated(tmp_path, break_it), MODULES))


def test_phase_class_not_available_on_the_unit(tmp_path):
    def break_it(rows):
        for r in rows:
            if r["record"] == "PHASE" and r["phase_id"] == "PH-010":
                r["phase_class"] = "CENTRIFUGE"
    assert any("has no phase class 'CENTRIFUGE'" in f
               for f in validate(_mutated(tmp_path, break_it), MODULES))


def test_order_gap_is_reported(tmp_path):
    def break_it(rows):
        for r in rows:
            if r["record"] == "PHASE" and r["phase_id"] == "PH-040":
                r["order"] = "9"
    assert any("gap-free sequence" in f for f in validate(_mutated(tmp_path, break_it), MODULES))


def test_unmapped_module_is_reported(tmp_path):
    def break_it(rows):
        for r in rows:
            if r["record"] == "PARAM" and r["name"] == "ph":
                r["module"] = ""
    assert any("not mapped to an equipment module" in f
               for f in validate(_mutated(tmp_path, break_it), MODULES))


def test_cleaning_recipe_must_end_in_drain(tmp_path, cip):
    rows = list(csv.DictReader((DATA / "recipe_cleaning.csv").open(encoding="utf-8-sig")))
    rows = [r for r in rows if r["phase_id"] != "CIP-040"]   # drop the DRAIN phase and its parameter
    p = tmp_path / "c.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    findings = validate(load_recipe(p), MODULES)
    assert any("does not end with a DRAIN phase" in f for f in findings)


def test_bad_recipe_type_and_missing_header(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("record,recipe_id,name,version,recipe_type,unit\n"
                 "HEADER,X,Y,1,sterilisation,BR2001\n")
    with pytest.raises(RecipeError, match="recipe_type"):
        load_recipe(p)
    p.write_text("record,recipe_id\nPHASE,X\n")
    with pytest.raises(RecipeError, match="no HEADER row"):
        load_recipe(p)


def test_parameter_pointing_at_an_unknown_phase(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("record,recipe_id,name,version,recipe_type,unit,phase_id,module,setpoint,low,high\n"
                 "HEADER,X,Y,1,production,BR2001,,,,,\n"
                 "PARAM,,temp,,,,PH-999,M,1,0,2\n")
    with pytest.raises(RecipeError, match="unknown phase PH-999"):
        load_recipe(p)
