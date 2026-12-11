"""Событийная дуэль: время следующей атаки = её номер / attack_speed."""

import math
import random

from .models import (
    AttackEvent, BattleResult, BattleSettings, CharacterStats, FighterResult,
    validate_pair, validate_seed,
)


def calculate_damage(
    attacker: CharacterStats, defender: CharacterStats,
    rng: random.Random, variance: float = 0.10,
) -> tuple[float, bool]:
    """D = max(0, Attack × U(1−v, 1+v) − Defense) × (CritMultiplier или 1).

    Защита применяется до множителя крита. Нулевой урон допустим.
    На каждую атаку расходуются два случайных числа, включая шанс 0/1.
    """
    base = attacker.attack * rng.uniform(1 - variance, 1 + variance)
    critical = rng.random() < attacker.crit_chance
    return max(0.0, base - defender.defense) * (attacker.crit_multiplier if critical else 1), critical


def simulate_battle(
    a: CharacterStats, b: CharacterStats, seed: int,
    settings: BattleSettings = BattleSettings(), *, record_log: bool = True,
) -> BattleResult:
    validate_pair((a, b))
    validate_seed(seed)
    rng = random.Random(seed)
    chars = (a, b)
    hp = [float(a.hp), float(b.hp)]
    attacks, crits, damage = [0, 0], [0, 0], [0.0, 0.0]
    events: list[AttackEvent] = []
    time = 0.0
    while min(hp) > 0:
        next_times = [(attacks[i] + 1) / chars[i].attack_speed for i in range(2)]
        time = min(next_times)
        if time > settings.max_duration + 1e-9:
            time = settings.max_duration
            break
        time = min(time, settings.max_duration)
        if math.isclose(next_times[0], next_times[1], rel_tol=0, abs_tol=1e-9):
            # При равном времени порядок случайный; погибший не отвечает.
            order = (0, 1) if rng.random() < 0.5 else (1, 0)
        else:
            order = (0,) if next_times[0] < next_times[1] else (1,)
        for i in order:
            j = 1 - i
            if hp[i] <= 0 or hp[j] <= 0:
                break
            raw, critical = calculate_damage(chars[i], chars[j], rng, settings.damage_variance)
            dealt = min(raw, hp[j])  # статистика не включает избыточный урон
            hp[j] = max(0.0, hp[j] - dealt)
            attacks[i] += 1
            crits[i] += int(critical)
            damage[i] += dealt
            if record_log:
                events.append(AttackEvent(time, chars[i].name, chars[j].name,
                                          raw, dealt, critical, hp[j], hp[0], hp[1]))
    winner = a.name if hp[1] <= 0 else b.name if hp[0] <= 0 else None
    fighters = [FighterResult(chars[i].name, attacks[i], crits[i], damage[i], hp[i]) for i in range(2)]
    return BattleResult(seed, winner, time, fighters[0], fighters[1], tuple(events))
