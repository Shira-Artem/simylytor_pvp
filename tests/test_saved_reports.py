"""Проверки поставляемых результатов против повторного расчёта движком."""

import json
from pathlib import Path

import pandas as pd
import pytest

from battle_sim.analytics import summarize
from battle_sim.exporting import load_configuration
from battle_sim.simulation import run_experiment

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("stem", ["baseline", "after", "holdout_baseline", "holdout_after"])
def test_saved_experiment_is_reproducible(stem):
    data = json.loads((ROOT / f"reports/{stem}.json").read_text(encoding="utf-8"))
    classes, settings = load_configuration(json.dumps(data["configuration"]))
    summary = data["summary"]
    replayed = run_experiment(classes, summary["battles"], summary["seed"], settings)
    assert replayed.dataframe().to_dict("records") == data["battles"]
    assert summarize(replayed)["mean_duration"] == summary["mean_duration"]
    csv = pd.read_csv(ROOT / f"reports/{stem}.csv", dtype={"seed": str})
    assert len(csv) == summary["battles"] == 1000
    assert csv.winner.value_counts().to_dict() == {
        name: stats["wins"] for name, stats in summary["fighters"].items() if stats["wins"]
    }


def test_report_summary_and_coursework_facts_match_artifacts():
    summary = json.loads((ROOT / "reports/summary.json").read_text(encoding="utf-8"))
    for stem in ("baseline", "after", "holdout_baseline", "holdout_after"):
        data = json.loads((ROOT / f"reports/{stem}.json").read_text(encoding="utf-8"))
        assert data["summary"] == summary[stem]
    assert len(summary["proposals"]) == 2
    assert summary["simulation_battles_total"] == 25700
    assert (ROOT / "docs/coursework_facts.md").read_bytes() == (ROOT / "reports/coursework_facts.md").read_bytes()
