from pathlib import Path

import pytest

from battle_sim.exporting import load_configuration


@pytest.fixture
def defaults():
    return load_configuration((Path(__file__).resolve().parents[1] / "data/default_classes.json").read_text(encoding="utf-8"))
