from dataclasses import replace

import pytest

from battle_sim.analytics import balance_score, summarize
from battle_sim.balancing import find_balance
from battle_sim.models import BattleSettings, LIMITS
from battle_sim.simulation import run_experiment


def test_two_calculated_proposals_and_independent_validation(defaults):
    classes, settings = defaults
    original = run_experiment(classes, 1000, 38, settings)
    progress = []
    search = find_balance(original, progress=progress.append)
    assert len(search.proposals) == 2
    assert search.candidates_tested > 10
    assert search.search_baseline.seed != search.validation_baseline.seed != original.seed
    assert progress[-1] == 1
    for p in search.proposals:
        assert len(p.validation.battles) >= 1000
        assert p.validation.seed == search.validation_baseline.seed
        assert p.improvement > 0
        assert balance_score(summarize(p.validation)) < balance_score(summarize(search.validation_baseline))
        changed = [(i, f) for i in range(2) for f in LIMITS
                   if getattr(classes[i], f) != getattr(p.classes[i], f)]
        assert changed == [(p.fighter_index, p.field)]
        assert p.validation.classes == p.classes
    assert original.classes == classes


def test_no_unverified_recommendations_for_zero_attack(defaults):
    # 0 → небольшая атака всё ещё меньше защиты; все проверенные серии — ничьи.
    classes = tuple(replace(c, attack=0) for c in defaults[0])
    original = run_experiment(classes, 50, 38, BattleSettings(1))
    result = find_balance(original, search_n=50)
    assert result.proposals == ()
    assert "не улучшили" in result.message


@pytest.mark.parametrize("kwargs", [{"search_n": 1}, {"search_n": True}, {"validation_n": 999}, {"validation_n": 100001}])
def test_invalid_search_parameters(defaults, kwargs):
    original = run_experiment(defaults[0], 1)
    with pytest.raises(ValueError):
        find_balance(original, **kwargs)


def test_search_reproducibility(defaults):
    source = run_experiment(defaults[0], 10, 38, defaults[1])
    first = find_balance(source, search_n=50)
    second = find_balance(source, search_n=50)
    assert [(p.field, p.new_value, p.validation.battles) for p in first.proposals] == [
        (p.field, p.new_value, p.validation.battles) for p in second.proposals]


def test_already_balanced_pair_does_not_force_recommendations(defaults):
    a, b = defaults[0]
    pair = (a, replace(a, name=b.name))
    source = run_experiment(pair, 1000, 38)
    result = find_balance(source)
    assert not result.proposals and result.candidates_tested == 0
    assert "не требуются" in result.message
