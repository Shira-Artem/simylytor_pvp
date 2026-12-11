from dataclasses import replace
import random

import pytest

from battle_sim.engine import calculate_damage, simulate_battle
from battle_sim.models import BattleSettings, CharacterStats


def fighter(name="A", **changes):
    return replace(CharacterStats(name, 100, 30, 10, 1, 0, 2), **changes)


def test_damage_formula_and_defense():
    a, b = fighter(), fighter("B")
    assert calculate_damage(a, b, random.Random(1), 0) == (20, False)
    assert calculate_damage(replace(a, crit_chance=1), b, random.Random(1), 0) == (40, True)
    assert calculate_damage(a, replace(b, defense=100), random.Random(1), 0) == (0, False)


def test_critical_probability_and_damage_bounds():
    a, b, rng = fighter(crit_chance=0.3), fighter("B"), random.Random(38)
    results = [calculate_damage(a, b, rng, 0.1) for _ in range(20_000)]
    assert 0.29 < sum(crit for _, crit in results) / len(results) < 0.31
    assert all(17 <= dmg <= 23 if not crit else 34 <= dmg <= 46 for dmg, crit in results)


def test_speed_and_scheduled_attacks():
    a, b = fighter(attack_speed=2, attack=0), fighter("B", attack=0)
    r = simulate_battle(a, b, 3, BattleSettings(2, 0))
    assert r.winner is None
    assert [e.time for e in r.events if e.attacker == "A"] == [0.5, 1, 1.5, 2]
    assert r.a.attacks == 4 and r.b.attacks == 2
    assert r.duration == 2


def test_first_attack_is_after_interval_and_no_attack_after_death():
    r = simulate_battle(fighter(attack=1000, attack_speed=2), fighter("B"), 0)
    assert r.winner == "A" and r.duration == 0.5
    assert r.a.damage == 100 and r.b.remaining_hp == 0
    assert r.b.attacks == 0 and len(r.events) == 1
    assert r.events[0].raw_damage > r.events[0].damage
    assert r.winner_hp == 100


def test_tie_break_has_no_permanent_first_player_advantage():
    a, b = fighter(attack=1000), fighter("B", attack=1000)
    wins = [simulate_battle(a, b, seed).winner for seed in range(1000)]
    assert 450 < wins.count("A") < 550
    assert "B" in wins


def test_no_damage_draw_and_non_tick_limit():
    r = simulate_battle(fighter(attack=0), fighter("B", attack=0), 0, BattleSettings(2.5))
    assert r.winner is None and r.duration == 2.5
    assert r.winner_hp == 0
    assert r.a.remaining_hp == r.b.remaining_hp == 100
    assert len(r.events) == 4
    assert max(e.time for e in r.events) <= 2.5


def test_limit_before_first_attack_and_exact_boundary():
    a, b = fighter(attack=1000), fighter("B", attack=0)
    early = simulate_battle(a, b, 1, BattleSettings(0.1))
    assert early.duration == 0.1 and early.events == () and early.winner is None
    boundary = simulate_battle(a, b, 1, BattleSettings(1))
    assert boundary.winner == "A" and boundary.duration == 1


def test_damage_hp_and_log_conservation(defaults):
    classes, settings = defaults
    r = simulate_battle(*classes, 123, settings)
    assert r.a.damage == pytest.approx(classes[1].hp - r.b.remaining_hp)
    assert r.b.damage == pytest.approx(classes[0].hp - r.a.remaining_hp)
    assert r.total_attacks == len(r.events)
    assert r.a.critical_hits + r.b.critical_hits == sum(e.critical for e in r.events)
    assert all(e.target_hp >= 0 and e.damage >= 0 for e in r.events)
    assert all(e.time <= f.time for e, f in zip(r.events, r.events[1:]))
    unlogged = simulate_battle(*classes, 123, settings, record_log=False)
    assert replace(r, events=()) == unlogged


def test_reproducibility_and_local_rng(defaults):
    classes, settings = defaults
    random.seed(85)
    state = random.getstate()
    assert simulate_battle(*classes, 38, settings) == simulate_battle(*classes, 38, settings)
    assert random.getstate() == state


@pytest.mark.parametrize("field,value", [
    ("hp", 0), ("attack", -1), ("defense", -1), ("attack_speed", 0),
    ("crit_chance", 1.01), ("crit_multiplier", 0.9), ("hp", float("nan")),
    ("attack", float("inf")), ("hp", True), ("hp", "100"), ("hp", 100001),
    ("name", ""), ("name", "Ничья"), ("name", "A\nB"),
])
def test_invalid_character(field, value):
    with pytest.raises(ValueError):
        fighter(**{field: value})


@pytest.mark.parametrize("kwargs", [{"max_duration": 0}, {"max_duration": 601},
                                      {"damage_variance": -0.1}, {"damage_variance": float("nan")}])
def test_invalid_settings(kwargs):
    with pytest.raises(ValueError):
        BattleSettings(**kwargs)


@pytest.mark.parametrize("seed", [-1, 2**64, 1.1, True])
def test_invalid_seed(seed):
    with pytest.raises(ValueError):
        simulate_battle(fighter(), fighter("B"), seed)


def test_duplicate_names():
    with pytest.raises(ValueError):
        simulate_battle(fighter(), fighter(), 1)
