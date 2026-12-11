"""Проверяемые входные данные и неизменяемые результаты боя."""

from dataclasses import dataclass
import math


LIMITS = {
    "hp": (1.0, 100_000.0),
    "attack": (0.0, 10_000.0),
    "defense": (0.0, 10_000.0),
    "attack_speed": (0.1, 10.0),
    "crit_chance": (0.0, 1.0),
    "crit_multiplier": (1.0, 5.0),
}
LABELS = {
    "hp": "Здоровье", "attack": "Базовый урон", "defense": "Защита",
    "attack_speed": "Атак в секунду", "crit_chance": "Шанс критического удара",
    "crit_multiplier": "Множитель критического урона",
}


def finite_number(value: object, low: float, high: float, label: str) -> None:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not low <= value <= high):
        raise ValueError(f"{label}: требуется конечное число от {low} до {high}.")


def validate_seed(seed: int) -> None:
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**64:
        raise ValueError("Seed должен быть целым числом от 0 до 2⁶⁴−1.")


@dataclass(frozen=True)
class CharacterStats:
    name: str
    hp: float
    attack: float
    defense: float
    attack_speed: float
    crit_chance: float
    crit_multiplier: float

    def __post_init__(self) -> None:
        if (not isinstance(self.name, str) or not self.name.strip()
                or len(self.name) > 40 or any(ord(c) < 32 for c in self.name)):
            raise ValueError("Название класса: от 1 до 40 символов без управляющих символов.")
        if self.name == "Ничья":
            raise ValueError("Название «Ничья» зарезервировано для результата боя.")
        for field, (low, high) in LIMITS.items():
            finite_number(getattr(self, field), low, high, LABELS[field])


@dataclass(frozen=True)
class BattleSettings:
    max_duration: float = 120.0
    damage_variance: float = 0.10

    def __post_init__(self) -> None:
        finite_number(self.max_duration, 0.1, 600, "Продолжительность")
        finite_number(self.damage_variance, 0, 0.5, "Отклонение урона")


def validate_pair(classes: tuple[CharacterStats, CharacterStats]) -> None:
    if len(classes) != 2 or not all(isinstance(c, CharacterStats) for c in classes):
        raise ValueError("Нужны ровно два игровых класса.")
    if classes[0].name == classes[1].name:
        raise ValueError("Названия классов должны различаться.")


@dataclass(frozen=True)
class AttackEvent:
    time: float
    attacker: str
    target: str
    raw_damage: float
    damage: float
    critical: bool
    target_hp: float
    hp_a: float
    hp_b: float


@dataclass(frozen=True)
class FighterResult:
    name: str
    attacks: int
    critical_hits: int
    damage: float
    remaining_hp: float


@dataclass(frozen=True)
class BattleResult:
    seed: int
    winner: str | None
    duration: float
    a: FighterResult
    b: FighterResult
    events: tuple[AttackEvent, ...]

    @property
    def total_attacks(self) -> int:
        return self.a.attacks + self.b.attacks

    @property
    def winner_hp(self) -> float:
        return next((p.remaining_hp for p in (self.a, self.b) if p.name == self.winner), 0.0)
