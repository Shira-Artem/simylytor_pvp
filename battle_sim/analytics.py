"""Статистика, интервалы Уилсона и объяснения по измеренным показателям."""

import math
from typing import Any

from .simulation import Experiment


def wilson_interval(wins: int, n: int) -> tuple[float, float]:
    if n < 1 or not 0 <= wins <= n:
        raise ValueError("Интервал требует n > 0 и 0 ≤ wins ≤ n.")
    z = 1.959963984540054
    p = wins / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    radius = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0, center - radius), min(1, center + radius)


def summarize(experiment: Experiment) -> dict[str, Any]:
    n = len(experiment.battles)
    if n == 0:
        raise ValueError("Эксперимент пуст.")
    df = experiment.dataframe()
    fighters = {}
    for prefix, character in zip(("a", "b"), experiment.classes):
        wins = sum(r.winner == character.name for r in experiment.battles)
        attacks = int(df[f"{prefix}_attacks"].sum())
        criticals = int(df[f"{prefix}_critical_hits"].sum())
        fighters[character.name] = {
            "wins": wins, "win_rate": wins / n, "win_rate_ci95": wilson_interval(wins, n),
            "mean_damage": float(df[f"{prefix}_damage"].mean()),
            "mean_attacks": float(df[f"{prefix}_attacks"].mean()),
            "total_attacks": attacks, "critical_hits": criticals,
            "observed_crit_rate": criticals / attacks if attacks else 0,
            "mean_remaining_hp": float(df[f"{prefix}_remaining_hp"].mean()),
            "damage_per_attack": float(df[f"{prefix}_damage"].sum()) / attacks if attacks else 0,
            "aggregate_dps": float(df[f"{prefix}_damage"].sum()) / float(df.duration.sum()),
        }
    draws = sum(r.winner is None for r in experiment.battles)
    winner_hp = df.loc[df.winner != "Ничья", "winner_hp"]
    return {
        "battles": n, "seed": experiment.seed, "draws": draws, "draw_rate": draws / n,
        "mean_duration": float(df.duration.mean()),
        "mean_winner_hp": float(winner_hp.mean()) if len(winner_hp) else None,
        "mean_total_damage": float((df.a_damage + df.b_damage).mean()),
        "fighters": fighters,
    }


def balance_score(summary: dict[str, Any]) -> float:
    """0 — идеальные 50/50 без ничьих; 1 — все ничьи или все победы одного."""
    a, b = [v["win_rate"] for v in summary["fighters"].values()]
    return abs(a - b) + summary["draw_rate"]


def is_balanced(summary: dict[str, Any]) -> bool:
    return summary["draw_rate"] <= 0.05 and all(
        0.45 <= p["win_rate"] <= 0.55 for p in summary["fighters"].values()
    )


def explain(experiment: Experiment) -> list[str]:
    s = summarize(experiment)
    lines = []
    if s["draw_rate"]:
        lines.append(f"Лимит {experiment.settings.max_duration:g} с достигнут в {s['draw_rate']:.1%} боёв. "
                     "Ничья означает, что оба участника остались живы; проверьте защиту и лимит времени.")
    for c in experiment.classes:
        p = s["fighters"][c.name]
        lo, hi = p["win_rate_ci95"]
        lines.append(
            f"{c.name}: {p['wins']} побед из {s['battles']} ({p['win_rate']:.1%}; "
            f"95% ДИ {lo:.1%}–{hi:.1%}). В среднем {p['mean_attacks']:.2f} атак, "
            f"{p['damage_per_attack']:.2f} фактического урона за атаку и "
            f"{p['aggregate_dps']:.2f} урона/с. Криты: {p['critical_hits']} из "
            f"{p['total_attacks']} атак ({p['observed_crit_rate']:.1%})."
        )
    a, b = experiment.classes
    pa, pb = s["fighters"][a.name], s["fighters"][b.name]
    if pa["wins"] != pb["wins"]:
        leader = a if pa["wins"] > pb["wins"] else b
        other = b if leader == a else a
        p = s["fighters"][leader.name]
        q = s["fighters"][other.name]
        lines.append(
            f"Чаще побеждает {leader.name}. Его средний оставшийся HP по всем боям — "
            f"{p['mean_remaining_hp']:.2f}. За бой он в среднем снимает "
            f"{p['mean_damage'] / other.hp:.1%} стартового HP противника; "
            f"{other.name} снимает {q['mean_damage'] / leader.hp:.1%} HP лидера. "
            f"В исходных параметрах HP: {leader.hp:g} против {other.hp:g}; "
            f"защита: {leader.defense:g} против {other.defense:g}; "
            f"скорость: {leader.attack_speed:g} против {other.attack_speed:g} атак/с. "
            "Эти измерения описывают преимущество, "
            "но не доказывают вклад отдельной характеристики. Такой вклад проверяется "
            "контролируемым изменением одного параметра в разделе балансировки."
        )
    else:
        lines.append("Число побед одинаково. Для оценки баланса учитывайте также ничьи и доверительные интервалы.")
    return lines
