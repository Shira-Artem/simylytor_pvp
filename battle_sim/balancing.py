"""Ограниченный поиск по одному параметру с отдельной проверочной выборкой."""

from dataclasses import dataclass, replace
from typing import Any, Callable

from .analytics import balance_score, is_balanced, summarize
from .models import CharacterStats, LIMITS
from .simulation import Experiment, run_experiment


@dataclass
class BalanceProposal:
    fighter_index: int
    field: str
    old_value: float
    new_value: float
    classes: tuple[CharacterStats, CharacterStats]
    search_summary: dict[str, Any]
    validation: Experiment
    baseline_score: float

    @property
    def improvement(self) -> float:
        return self.baseline_score - balance_score(summarize(self.validation))


@dataclass
class BalanceSearch:
    search_baseline: Experiment
    validation_baseline: Experiment
    proposals: tuple[BalanceProposal, ...]
    candidates_tested: int
    validation_candidates: int
    message: str


def find_balance(
    source: Experiment, *, search_n: int = 300, validation_n: int = 1000,
    progress: Callable[[float], None] | None = None,
) -> BalanceSearch:
    if (isinstance(search_n, bool) or not isinstance(search_n, int) or not 50 <= search_n <= 5000
            or isinstance(validation_n, bool) or not isinstance(validation_n, int)
            or not 1000 <= validation_n <= 100_000):
        raise ValueError("Поиск: 50–5000 боёв; проверка: 1000–100000 боёв.")
    # Две непересекающиеся серии seeds. Внутри серии варианты используют общие seeds.
    search_seed = (source.seed + 104729) % 2**64
    validation_seed = (source.seed + 130363) % 2**64
    base = run_experiment(source.classes, search_n, search_seed, source.settings)
    base_s = summarize(base)
    validation_base = run_experiment(source.classes, validation_n, validation_seed, source.settings)
    val_score = balance_score(summarize(validation_base))
    if is_balanced(summarize(source)) and is_balanced(base_s):
        return BalanceSearch(base, validation_base, (), 0, 0,
                             "Исходный баланс уже в целевом диапазоне. Изменения не требуются.")
    values = list(base_s["fighters"].values())
    leader = 0 if values[0]["wins"] >= values[1]["wins"] else 1
    candidates = []
    for i, character in enumerate(source.classes):
        for field in ("hp", "attack", "defense", "attack_speed", "crit_chance", "crit_multiplier"):
            # При большом числе ничьих уменьшаем защиту/HP или усиливаем атаку обоих.
            if base_s["draw_rate"] > 0.5:
                direction = -1 if field in ("hp", "defense") else 1
            else:
                direction = -1 if i == leader else 1
            old = getattr(character, field)
            low, high = LIMITS[field]
            for fraction in (0.05, 0.10, 0.20, 0.35):
                step = max(abs(old), 0.1 if field == "crit_chance" else 1.0) * fraction
                new = round(min(high, max(low, old + direction * step)), 6)
                if new == old:
                    continue
                pair = list(source.classes)
                pair[i] = replace(character, **{field: new})
                candidates.append((i, field, old, new, tuple(pair)))
    ranked = []
    for index, (i, field, old, new, pair) in enumerate(candidates):
        result = run_experiment(pair, search_n, search_seed, source.settings)
        stats = summarize(result)
        if balance_score(stats) < balance_score(base_s):
            ranked.append((balance_score(stats), abs(new - old) / max(abs(old), 1),
                           i, field, old, new, pair, stats))
        if progress:
            progress(0.75 * (index + 1) / max(1, len(candidates)))
    ranked.sort(key=lambda r: (r[0], r[1]))
    # Проверяем до шести лучших разных рычагов, избегая двух шагов того же параметра.
    shortlist, seen = [], set()
    for item in ranked:
        key = (item[2], item[3])
        if key not in seen:
            shortlist.append(item)
            seen.add(key)
        if len(shortlist) == 6:
            break
    proposals = []
    for index, (_, _, i, field, old, new, pair, stats) in enumerate(shortlist):
        checked = run_experiment(pair, validation_n, validation_seed, source.settings)
        if balance_score(summarize(checked)) < val_score:
            proposals.append(BalanceProposal(i, field, old, new, pair, stats, checked, val_score))
        if progress:
            progress(0.75 + 0.25 * (index + 1) / len(shortlist))
    proposals.sort(key=lambda p: (-p.improvement, abs(p.new_value - p.old_value) / max(abs(p.old_value), 1)))
    selected = tuple(proposals[:2])
    if progress:
        progress(1.0)
    message = (f"Подтверждено предложений: {len(selected)}. Изменения проверены отдельно от поисковой выборки."
               if selected else "Проверенные варианты не улучшили баланс. Неподтверждённые изменения не предлагаются.")
    return BalanceSearch(base, validation_base, selected, len(candidates), len(shortlist), message)
