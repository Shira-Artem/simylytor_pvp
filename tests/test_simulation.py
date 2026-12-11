from dataclasses import replace
import io
import json

import pandas as pd
import pytest

from battle_sim.analytics import balance_score, explain, is_balanced, summarize, wilson_interval
from battle_sim.exporting import (
    battle_log_csv, battle_log_dataframe, configuration_json, experiment_csv,
    load_configuration, results_json,
)
from battle_sim.simulation import run_experiment


def test_1000_battles_stats_and_replay(defaults):
    classes, settings = defaults
    progress = []
    e = run_experiment(classes, 1000, 38, settings, progress.append)
    s = summarize(e)
    assert len(e.dataframe()) == s["battles"] == 1000
    assert sum(p["wins"] for p in s["fighters"].values()) + s["draws"] == 1000
    assert sum(p["win_rate"] for p in s["fighters"].values()) + s["draw_rate"] == pytest.approx(1)
    assert progress[-1] == 1 and progress == sorted(progress)
    assert len({b.seed for b in e.battles}) == 1000
    assert replace(e.replay(999), events=()) == e.battles[999]
    other = run_experiment(classes, 1000, 38, settings)
    assert e.battles == other.battles
    assert len(explain(e)) >= 3


def test_all_draw_statistics(defaults):
    classes, settings = defaults
    classes = tuple(replace(c, attack=0) for c in classes)
    e = run_experiment(classes, 5, 38, settings)
    s = summarize(e)
    assert s["draw_rate"] == 1 and s["mean_winner_hp"] is None
    assert s["mean_total_damage"] == 0 and balance_score(s) == 1 and not is_balanced(s)
    assert all(p["mean_damage"] == 0 for p in s["fighters"].values())
    assert "Лимит" in explain(e)[0]


def test_wilson_known_values_and_extremes():
    lo, hi = wilson_interval(500, 1000)
    assert lo == pytest.approx(0.4690696, abs=1e-6)
    assert hi == pytest.approx(0.5309304, abs=1e-6)
    assert wilson_interval(0, 1000)[0] == pytest.approx(0, abs=1e-15)
    assert wilson_interval(1000, 1000)[1] == pytest.approx(1)
    with pytest.raises(ValueError):
        wilson_interval(0, 0)


@pytest.mark.parametrize("n", [0, -1, 100001, 1.5, True])
def test_invalid_batch_size(defaults, n):
    with pytest.raises(ValueError):
        run_experiment(defaults[0], n)


def test_configuration_round_trip(defaults):
    assert load_configuration(configuration_json(*defaults)) == defaults


@pytest.mark.parametrize("text", ["not json", "[]", "{}", '{"schema_version": 2}',
                                    '{"schema_version": 1, "classes": [], "settings": {}}',
                                    '{"schema_version": true}'])
def test_malformed_configuration(text):
    with pytest.raises(ValueError):
        load_configuration(text)


def test_exports_are_complete_and_exact(defaults):
    e = run_experiment(defaults[0], 10, 38, defaults[1])
    data = json.loads(results_json(e))
    assert data["summary"]["battles"] == len(data["battles"]) == 10
    assert data["configuration"]["classes"][0]["name"] == e.classes[0].name
    csv = experiment_csv(e)
    assert csv.startswith(b"\xef\xbb\xbf")
    df = pd.read_csv(io.BytesIO(csv), dtype={"seed": str})
    assert len(df) == 10 and int(df.iloc[0].seed) == e.battles[0].seed
    assert df.duration.mean() == pytest.approx(data["summary"]["mean_duration"])
    r = e.replay(0)
    log = pd.read_csv(io.BytesIO(battle_log_csv(r)))
    assert len(log) == r.total_attacks
    assert set(log.attacker).issubset({c.name for c in e.classes})
    assert log.damage.sum() == pytest.approx(r.a.damage + r.b.damage)
    with pytest.raises(IndexError):
        e.replay(10)


def test_empty_log_has_headers(defaults):
    from battle_sim.models import BattleSettings
    from battle_sim.engine import simulate_battle
    r = simulate_battle(*defaults[0], 1, BattleSettings(0.1))
    df = pd.read_csv(io.BytesIO(battle_log_csv(r)))
    assert len(df) == 0 and "time" in df.columns
    assert battle_log_dataframe(r).empty
