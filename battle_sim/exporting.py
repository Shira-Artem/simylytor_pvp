"""Версионированный JSON и CSV UTF-8 BOM для Excel и пояснительной записки."""

from dataclasses import asdict
import json

import pandas as pd

from .analytics import summarize
from .models import BattleResult, BattleSettings, CharacterStats, validate_pair
from .simulation import Experiment


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)


def configuration_json(classes: tuple[CharacterStats, CharacterStats], settings: BattleSettings) -> str:
    validate_pair(classes)
    return json_text({"schema_version": 1, "classes": [asdict(c) for c in classes], "settings": asdict(settings)})


def load_configuration(text: str) -> tuple[tuple[CharacterStats, CharacterStats], BattleSettings]:
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise ValueError("Поддерживается schema_version: 1.")
        classes = tuple(CharacterStats(**c) for c in data["classes"])
        validate_pair(classes)
        return classes, BattleSettings(**data["settings"])
    except (TypeError, KeyError, json.JSONDecodeError) as error:
        raise ValueError(f"Некорректная конфигурация JSON: {error}") from error


def results_json(experiment: Experiment) -> str:
    return json_text({
        "schema_version": 1, "engine_version": "1.0.0",
        "configuration": json.loads(configuration_json(experiment.classes, experiment.settings)),
        "summary": summarize(experiment), "battles": experiment.dataframe().to_dict("records"),
    })


def experiment_csv(experiment: Experiment) -> bytes:
    return experiment.dataframe().to_csv(index=False).encode("utf-8-sig")


def battle_log_dataframe(result: BattleResult) -> pd.DataFrame:
    columns = ["time", "attacker", "target", "raw_damage", "damage", "critical", "target_hp", "hp_a", "hp_b"]
    return pd.DataFrame([asdict(e) for e in result.events], columns=columns)


def battle_log_csv(result: BattleResult) -> bytes:
    return battle_log_dataframe(result).to_csv(index=False).encode("utf-8-sig")
