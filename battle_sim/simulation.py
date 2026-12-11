"""Массовый эксперимент с независимым seed каждого боя и повтором журнала."""

from dataclasses import asdict, dataclass
import random
from typing import Callable

import pandas as pd

from .engine import simulate_battle
from .models import BattleResult, BattleSettings, CharacterStats, validate_pair, validate_seed


@dataclass
class Experiment:
    classes: tuple[CharacterStats, CharacterStats]
    settings: BattleSettings
    seed: int
    battles: tuple[BattleResult, ...]

    def dataframe(self) -> pd.DataFrame:
        rows = []
        for index, result in enumerate(self.battles, 1):
            row = {
                "battle": index, "seed": result.seed, "winner": result.winner or "Ничья",
                "duration": result.duration, "total_attacks": result.total_attacks,
                "winner_hp": result.winner_hp,
            }
            for prefix, fighter in (("a", result.a), ("b", result.b)):
                row.update({f"{prefix}_{key}": value for key, value in asdict(fighter).items()})
            rows.append(row)
        return pd.DataFrame(rows)

    def replay(self, index: int) -> BattleResult:
        if not 0 <= index < len(self.battles):
            raise IndexError("Номер боя вне эксперимента.")
        return simulate_battle(*self.classes, self.battles[index].seed, self.settings)


def run_experiment(
    classes: tuple[CharacterStats, CharacterStats], n: int = 1000, seed: int = 38,
    settings: BattleSettings = BattleSettings(),
    progress: Callable[[float], None] | None = None,
) -> Experiment:
    validate_pair(classes)
    validate_seed(seed)
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 100_000:
        raise ValueError("Количество боёв: целое число от 1 до 100000.")
    master = random.Random(seed)
    results = []
    for i in range(n):
        results.append(simulate_battle(*classes, master.getrandbits(64), settings, record_log=False))
        if progress and ((i + 1) % max(1, n // 100) == 0 or i + 1 == n):
            progress((i + 1) / n)
    return Experiment(classes, settings, seed, tuple(results))
