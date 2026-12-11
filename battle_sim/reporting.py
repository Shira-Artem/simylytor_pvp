"""Воспроизводимые материалы курсовой: python -m battle_sim.reporting."""

import argparse
from dataclasses import asdict
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
import platform

from .analytics import balance_score, explain, is_balanced, summarize
from .balancing import find_balance
from .charts import comparison_chart
from .exporting import (
    battle_log_csv, configuration_json, experiment_csv, json_text,
    load_configuration, results_json,
)
from .models import LABELS
from .simulation import Experiment, run_experiment

ROOT = Path(__file__).resolve().parents[1]


def save_experiment(folder: Path, stem: str, experiment: Experiment) -> None:
    (folder / f"{stem}.json").write_text(results_json(experiment), encoding="utf-8")
    (folder / f"{stem}.csv").write_bytes(experiment_csv(experiment))


def generate_reports(output: Path, seed: int = 38) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    classes, settings = load_configuration((ROOT / "data/default_classes.json").read_text(encoding="utf-8"))
    before = run_experiment(classes, 1000, seed, settings)
    search = find_balance(before)
    save_experiment(output, "baseline", before)
    save_experiment(output, "search_baseline", search.search_baseline)
    save_experiment(output, "validation_baseline", search.validation_baseline)
    (output / "baseline_battle_1.csv").write_bytes(battle_log_csv(before.replay(0)))
    proposals = []
    for i, proposal in enumerate(search.proposals, 1):
        save_experiment(output, f"proposal_{i}_validation", proposal.validation)
        proposals.append({
            "rank": i, "class": classes[proposal.fighter_index].name, "field": proposal.field,
            "old_value": proposal.old_value, "new_value": proposal.new_value,
            "search_summary": proposal.search_summary,
            "validation_summary": summarize(proposal.validation),
            "score_improvement": proposal.improvement,
        })
    # Повторный демонстрационный эксперимент сопоставим с исходным по n и seed.
    after = run_experiment(search.proposals[0].classes if search.proposals else classes, 1000, seed, settings)
    save_experiment(output, "after", after)
    (output / "balanced_classes.json").write_text(configuration_json(after.classes, settings), encoding="utf-8")
    (output / "after_battle_1.csv").write_bytes(battle_log_csv(after.replay(0)))
    # Третий seed — окончательная проверка выбранного варианта, без повторного отбора.
    holdout_seed = (seed + 155921) % 2**64
    holdout_before = run_experiment(classes, 1000, holdout_seed, settings)
    holdout_after = run_experiment(after.classes, 1000, holdout_seed, settings)
    save_experiment(output, "holdout_baseline", holdout_before)
    save_experiment(output, "holdout_after", holdout_after)
    comparison_chart(before, after).write_html(output / "comparison.html", include_plotlyjs=True)
    summary = {
        "generated_local_date": datetime.now().date().isoformat(),
        "environment": {"python": platform.python_version(), **{p: version(p) for p in ("streamlit", "pandas", "plotly", "pytest")}},
        "baseline": summarize(before), "after": summarize(after),
        "validation_baseline": summarize(search.validation_baseline),
        "holdout_baseline": summarize(holdout_before), "holdout_after": summarize(holdout_after),
        "candidates_tested": search.candidates_tested,
        "validation_candidates": search.validation_candidates,
        "search_n": len(search.search_baseline.battles),
        "search_seed": search.search_baseline.seed,
        "proposals": proposals, "message": search.message,
        "simulation_battles_total": (
            1000 + len(search.search_baseline.battles) + len(search.validation_baseline.battles)
            + search.candidates_tested * len(search.search_baseline.battles)
            + search.validation_candidates * 1000 + 1000 + 2000
        ),
    }
    (output / "summary.json").write_text(json_text(summary), encoding="utf-8")
    lines = [
        "# Фактические сведения для курсового проекта №38", "",
        "Этот файл сформирован программой `python -m battle_sim.reporting`. Числа получены реальными запусками; "
        "полные данные находятся в `reports/`. Полная пояснительная записка на этом этапе не составляется.", "",
        "## Назначение и цель", "",
        "Game Battle Balance Simulator — локальный инструмент разработчика игр для массового моделирования "
        "дуэлей двух классов, измерения дисбаланса и экспериментальной проверки изменений характеристик.", "",
        "Цель разработки: сделать настройку баланса воспроизводимой, измеримой и объяснимой.", "",
        "## Технологии и структура", "",
        f"Фактическое окружение запуска: {summary['environment']}.", "",
        "`app.py` — Streamlit; `models.py` — данные и валидация; `engine.py` — дуэль; "
        "`simulation.py` — серии боёв; `analytics.py` — статистика; `balancing.py` — поиск; "
        "`charts.py` — Plotly; `exporting.py` — JSON/CSV; `reporting.py` — этот отчёт. "
        "Также: `data/`, `tests/`, `docs/`, `reports/`.", "",
        "## Алгоритм симуляции", "",
        "Событийное время: номер очередной атаки / скорость. Первая атака наступает через один интервал. "
        "Равные времена разрешаются случайным порядком, погибший не отвечает. "
        "D = max(0, Attack × U(1−v, 1+v) − Defense) × M; M равен множителю крита "
        "с заданной вероятностью, иначе 1. Фактический урон = min(D, HP цели). "
        "Оба живы к лимиту — ничья. Локальный Random и отдельные seeds боёв обеспечивают повторяемость.", "",
        "## Алгоритм балансировки", "",
        "Изменяется ровно одна характеристика на 5/10/20/35% в направлении ослабления лидера или усиления "
        "отстающего. При большинстве ничьих рассматриваются снижение HP/защиты и рост наступательных параметров. "
        "При нулевом значении используется минимальная база шага; диапазоны характеристик сохраняются. "
        "Рейтинг: |pA−pB|+pDraw. Все доли рассчитаны от всех боёв. Цель: обе доли в 45–55%, ничьи ≤5%. "
        "Это проектный критерий, не универсальная норма баланса.", "",
        f"Проверено {search.candidates_tested} вариантов по {len(search.search_baseline.battles)} боёв "
        f"(seed {search.search_baseline.seed}). До шести лучших разных параметров проверяются на "
        f"1000 боях (seed {search.validation_baseline.seed}); "
        f"в этом запуске проверено {search.validation_candidates}. "
        "В каждой серии одинаковые seeds использованы для исходного и изменённых вариантов. "
        "Выбор двух улучшений по проверочной серии создаёт эффект отбора; поэтому лучший вариант "
        "дополнительно проверен без нового отбора на третьем seed.", "",
        "## Исходные параметры", "",
        "| Класс | HP | Attack | Defense | Скорость | Шанс крита | Множитель |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for c in classes:
        lines.append(f"| {c.name} | {c.hp:g} | {c.attack:g} | {c.defense:g} | {c.attack_speed:g} | {c.crit_chance:.0%} | {c.crit_multiplier:g} |")
    lines += ["", f"Лимит боя: {settings.max_duration:g} с; разброс урона: ±{settings.damage_variance:.0%}.", "",
              "## Проведённые эксперименты", "",
              "| Серия | N | Seed | Победы первого класса | Победы второго класса | Ничьи | Среднее время, с |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    series = [("Исходный", before), ("Поисковый контроль", search.search_baseline),
              ("Проверочный контроль", search.validation_baseline)]
    series += [(f"Вариант {i}", p.validation) for i, p in enumerate(search.proposals, 1)]
    series += [("После изменения", after), ("Финальный контроль", holdout_before), ("Финальная проверка", holdout_after)]
    for label, e in series:
        s = summarize(e)
        p = list(s["fighters"].values())
        lines.append(f"| {label} | {s['battles']} | {e.seed} | {p[0]['wins']} ({p[0]['win_rate']:.1%}) "
                     f"| {p[1]['wins']} ({p[1]['win_rate']:.1%}) | {s['draws']} | {s['mean_duration']:.4f} |")
    lines += ["", f"Всего симулировано при создании отчёта: {summary['simulation_battles_total']} боёв "
              "(без учёта повторного восстановления двух журналов).", "", "## Два предложения", ""]
    for i, p in enumerate(search.proposals, 1):
        stats = summarize(p.validation)
        lines.append(f"{i}. {classes[p.fighter_index].name}: {LABELS[p.field]} "
                     f"{p.old_value:g} → {p.new_value:g}. "
                     + "; ".join(f"{name}: {v['win_rate']:.1%} побед" for name, v in stats["fighters"].items())
                     + f". Улучшение рейтинга: {p.improvement:.4f}.")
    if not search.proposals:
        lines.append(search.message)
    lines += ["", "Предложения — альтернативы, совместное применение не проверено. "
              "В повторном эксперименте выбран первый вариант.", "", "## Измеренные показатели и объяснение", ""]
    lines += ["- " + line for line in explain(before)]
    for label, e in (("До", before), ("После", after)):
        s = summarize(e)
        lines += ["", f"{label}: средний суммарный урон {s['mean_total_damage']:.4f}; "
                  f"средний HP победителя {s['mean_winner_hp']}; рейтинг {balance_score(s):.4f}."]
        for name, p in s["fighters"].items():
            lo, hi = p["win_rate_ci95"]
            lines.append(f"- {name}: средний урон {p['mean_damage']:.4f}; средние атаки "
                         f"{p['mean_attacks']:.4f}; криты {p['critical_hits']}/{p['total_attacks']}; "
                         f"95% ДИ доли побед {lo:.2%}–{hi:.2%}.")
    lines += ["", "## Выводы и ограничения", "",
              f"Повторный эксперимент {'достиг' if is_balanced(summarize(after)) else 'не достиг'} "
              "целевого диапазона. "
              f"Рейтинг изменился с {balance_score(summarize(before)):.4f} до {balance_score(summarize(after)):.4f}. "
              f"Финальная независимая проверка: рейтинг "
              f"{balance_score(summarize(holdout_before)):.4f} → {balance_score(summarize(holdout_after)):.4f}.", "",
              "Модель описывает только автоатаки: без движения, способностей, маны, лечения и принятия "
              "тактических решений. ИИ представлен автономной событийной политикой атаки и алгоритмом "
              "экспериментального поиска параметров; машинное обучение не используется. "
              "Поиск ограничен сеткой и одним параметром, глобальный оптимум не гарантируется. "
              "Интервалы Уилсона оценивают случайность выборки, но не достоверность самой модели. "
              "Средний урон ограничен HP противника, поэтому его нельзя трактовать как независимую оценку силы. "
              "При новых правилах, характеристиках или seed эксперимент следует повторить.", "",
              "## Файлы доказательств", "",
              "`reports/baseline.*`, `after.*` — сопоставимые серии; `proposal_*_validation.*` — подтверждение "
              "двух предложений; `validation_baseline.*` — их контроль; `holdout_*.*` — финальная проверка; "
              "`summary.json` — сводка; `balanced_classes.json` — выбранные параметры; "
              "`*_battle_1.csv` — примеры журналов; `comparison.html` — автономный интерактивный график. "
              "`reports/pytest.xml` содержит фактический результат последнего запуска тестов.", ""]
    (output / "coursework_facts.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Сформировать реальные эксперименты курсового проекта №38")
    parser.add_argument("--output", type=Path, default=ROOT / "reports")
    parser.add_argument("--seed", type=int, default=38)
    args = parser.parse_args()
    summary = generate_reports(args.output, args.seed)
    # Docs описывает именно сохранённый канонический запуск, а не произвольную локальную серию.
    if args.output.resolve() == (ROOT / "reports").resolve():
        (ROOT / "docs").mkdir(exist_ok=True)
        (ROOT / "docs/coursework_facts.md").write_text(
            (args.output / "coursework_facts.md").read_text(encoding="utf-8"), encoding="utf-8")
    print(json_text({key: summary[key] for key in ("baseline", "after", "proposals", "simulation_battles_total")}))


if __name__ == "__main__":
    main()
