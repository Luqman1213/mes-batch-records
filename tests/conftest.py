import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
TODAY = date(2026, 12, 16)
MODULES = {
    "BR2001": ["DOSE", "HEAT", "HOLD", "AGITATE", "COOL", "TRANSFER",
               "PRE_RINSE", "CIP_WASH", "FINAL_RINSE", "DRAIN"],
    "CF3010": ["TRANSFER", "DRAIN"],
}


@pytest.fixture(scope="session", autouse=True)
def data():
    subprocess.run([sys.executable, str(ROOT / "tools" / "generate_data.py")],
                   check=True, capture_output=True)
    return DATA


@pytest.fixture(scope="session")
def recipe():
    from mesbatch.recipe import load_recipe
    return load_recipe(DATA / "recipe_production.csv")


@pytest.fixture(scope="session")
def cip():
    from mesbatch.recipe import load_recipe
    return load_recipe(DATA / "recipe_cleaning.csv")


@pytest.fixture
def record():
    from mesbatch.ebr import load_batch_record
    return lambda bid: load_batch_record(DATA / f"ebr_{bid}.csv", DATA / f"audit_{bid}.csv")
