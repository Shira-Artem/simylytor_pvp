"""Русскоязычный интерфейс лаборатории баланса. Запуск: streamlit run app.py."""

from dataclasses import asdict
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from battle_sim.analytics import balance_score, explain, is_balanced, summarize
from battle_sim.balancing import find_balance
from battle_sim.charts import (
    comparison_chart, damage_chart, duration_chart, hp_chart, stats_chart, win_chart,
)
from battle_sim.exporting import (
    battle_log_csv, battle_log_dataframe, configuration_json, experiment_csv,
    load_configuration, results_json,
)
from battle_sim.models import BattleSettings, CharacterStats, LABELS, LIMITS
from battle_sim.simulation import run_experiment

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Battle Balance · Лаборатория", page_icon="⚔", layout="wide")

st.markdown("""
<style>
:root { --ink:#172b4d; --warrior:#2663be; --assassin:#b63660; --muted:#54647d; }
.block-container { max-width:1420px; padding-top:4rem; padding-bottom:3rem; }
h1,h2,h3 { font-family:Bahnschrift,'Segoe UI',sans-serif; letter-spacing:-.02em; }
h1 { font-size:clamp(2rem,4vw,3rem) !important; }
.eyebrow { color:var(--muted); font:600 .78rem Consolas,monospace; letter-spacing:.14em; }
.lede { color:var(--muted); max-width:760px; margin-bottom:1.5rem; }
[data-testid="stMetric"] { background:white; border:1px solid #dce3ee; border-radius:12px; padding:16px; }
[data-testid="stMetricValue"] { font-variant-numeric:tabular-nums; }
[data-baseweb="tab-list"] { gap:8px; border-bottom:1px solid #dce3ee; flex-wrap:wrap; }
button[data-baseweb="tab"] { min-height:48px; }
.balance-track { display:flex; height:18px; border-radius:6px; overflow:hidden; position:relative; }
.balance-wrap { position:relative; margin:18px 0 8px; }
.balance-wrap::after { content:''; position:absolute; left:50%; top:-4px; height:26px; border-left:2px solid #172b4d; }
.track-labels { display:flex; justify-content:space-between; color:var(--muted); font-size:.85rem; margin-bottom:24px; }
.class-title { border-left:4px solid var(--warrior); padding-left:14px; margin:8px 0 18px; }
.class-title.assassin { border-color:var(--assassin); }
@media(max-width:640px) { .block-container { padding:4rem 1rem 1rem; } h1 { font-size:2rem !important; } }
@media(prefers-reduced-motion:reduce) { * { animation:none !important; transition:none !important; } }
</style>
""", unsafe_allow_html=True)


def set_configuration(classes, settings):
    st.session_state.classes = classes
    st.session_state.settings = settings
    for i, character in enumerate(classes):
        for field in LABELS:
            st.session_state[f"stat_{i}_{field}"] = float(getattr(character, field))
    st.session_state.limit_seconds = float(settings.max_duration)
    st.session_state.variance = float(settings.damage_variance * 100)


def apply_proposal(proposal):
    set_configuration(proposal.classes, st.session_state.experiment.settings)
    st.session_state.notice = "Изменение применено к настройкам. Запустите повторный эксперимент."


if "classes" not in st.session_state:
    set_configuration(*load_configuration((ROOT / "data/default_classes.json").read_text(encoding="utf-8")))
if "pending_configuration" in st.session_state:
    set_configuration(*st.session_state.pop("pending_configuration"))

st.markdown('<div class="eyebrow">GAME AI / КУРСОВОЙ ПРОЕКТ №38</div>', unsafe_allow_html=True)
st.title("Лаборатория боевого баланса")
st.markdown('<p class="lede">Воин против Ассасина. Проверьте преимущество в тысячах дуэлей, '
            'сравните результаты и подберите характеристики на основе измерений.</p>', unsafe_allow_html=True)

if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))

experiment = st.session_state.get("experiment")
if experiment:
    summary = summarize(experiment)
    cols = st.columns(4)
    cols[0].metric("Проведено боёв", f"{summary['battles']:,}".replace(",", " "))
    for i, c in enumerate(experiment.classes):
        cols[i + 1].metric(f"Победы · {c.name}", f"{summary['fighters'][c.name]['win_rate']:.1%}")
    cols[3].metric("Ничьи", f"{summary['draw_rate']:.1%}")
    a_rate, b_rate = [summary["fighters"][c.name]["win_rate"] * 100 for c in experiment.classes]
    st.markdown(f'<div class="balance-wrap"><div class="balance-track">'
                f'<span style="width:{a_rate}%;background:#2663be"></span>'
                f'<span style="width:{summary["draw_rate"]*100}%;background:#7a879b"></span>'
                f'<span style="width:{b_rate}%;background:#b63660"></span></div></div>'
                '<div class="track-labels"><span>Результат последнего эксперимента</span><span>Центр: 50/50</span></div>',
                unsafe_allow_html=True)
    st.caption(f"Seed {experiment.seed} · лимит {experiment.settings.max_duration:g} с · "
               f"разброс урона ±{experiment.settings.damage_variance:.0%}")
    if experiment.classes != st.session_state.classes or experiment.settings != st.session_state.settings:
        st.info("Настройки изменились. Показанные результаты относятся к предыдущей конфигурации.")
else:
    st.info("Начните с 1000 дуэлей во вкладке «Эксперимент». Характеристики доступны во вкладке «Классы».")

run_tab, classes_tab, analytics_tab, balance_tab, log_tab, export_tab = st.tabs(
    ["Эксперимент", "Классы", "Аналитика", "Балансировка", "Журнал боя", "Экспорт"]
)

with run_tab:
    left, right = st.columns([1.05, 1.4], gap="large")
    with left:
        st.subheader("Новый эксперимент")
        n = st.number_input("Количество боёв", min_value=1, max_value=100_000, value=1000, step=100, key="n")
        seed = st.number_input("Seed эксперимента", min_value=0, max_value=2**53 - 1, value=38, step=1, key="seed")
        st.caption("Для курсовой используйте минимум 1000 боёв. Одинаковые настройки и seed воспроизводят результат.")
        st.caption("Активные классы: " + " / ".join(c.name for c in st.session_state.classes))
        if st.button("Запустить эксперимент", type="primary", width="stretch", key="run"):
            bar = st.progress(0.0, text="Симуляция дуэлей…")
            result = run_experiment(st.session_state.classes, int(n), int(seed), st.session_state.settings,
                                    progress=lambda p: bar.progress(p, text="Симуляция дуэлей…"))
            if experiment:
                st.session_state.previous = experiment
            st.session_state.experiment = result
            st.session_state.pop("balance", None)
            bar.empty()
            st.rerun()
    with right:
        if experiment:
            st.plotly_chart(win_chart(experiment), width="stretch", key="run_wins")
            st.success("Баланс в целевом диапазоне 45–55%." if is_balanced(summary)
                       else "Эксперимент завершён. Откройте аналитику и проверьте варианты балансировки.")
        else:
            st.plotly_chart(stats_chart(st.session_state.classes), width="stretch", key="run_stats")
    with st.expander("Правила дуэли и воспроизводимость"):
        st.markdown("""
Первая атака происходит через `1 / скорость` секунд. Каждая следующая — по тому же расписанию.
При совпадении времени случайно выбирается порядок; погибший участник не атакует.

`Урон = max(0, Attack × U(1−v, 1+v) − Defense) × (CritMultiplier при крите, иначе 1)`

Урон ограничивается оставшимся HP цели. Если оба участника живы к лимиту времени — ничья.
Каждый бой получает отдельный seed; любой бой можно восстановить по журналу.
        """)

with classes_tab:
    st.subheader("Характеристики классов")
    st.caption("Изменения вступают в силу после сохранения. Вероятность крита задаётся долей: 0.30 = 30%.")
    with st.form("class_settings"):
        columns = st.columns(2, gap="large")
        new_classes = []
        for i, column in enumerate(columns):
            c = st.session_state.classes[i]
            with column:
                css_class = "class-title" + (" assassin" if i else "")
                st.markdown(f'<h3 class="{css_class}">{escape(c.name)}</h3>', unsafe_allow_html=True)
                fields = {}
                for field, label in LABELS.items():
                    low, high = LIMITS[field]
                    step = 0.01 if field in ("crit_chance", "attack_speed") else 0.1 if field == "crit_multiplier" else 1.0
                    fields[field] = st.number_input(label, min_value=low, max_value=high, step=step,
                                                     key=f"stat_{i}_{field}")
                new_classes.append(CharacterStats(c.name, **fields))
        c1, c2 = st.columns(2)
        limit = c1.number_input("Лимит боя, с", min_value=0.1, max_value=600.0, step=10.0, key="limit_seconds")
        variance = c2.number_input("Случайное отклонение урона, ±%", min_value=0.0, max_value=50.0,
                                   step=1.0, key="variance")
        if st.form_submit_button("Сохранить настройки", type="primary"):
            st.session_state.classes = tuple(new_classes)
            st.session_state.settings = BattleSettings(limit, variance / 100)
            st.session_state.notice = "Настройки сохранены. Можно запускать эксперимент."
            st.rerun()
    st.plotly_chart(stats_chart(st.session_state.classes), width="stretch", key="class_stats")
    with st.expander("Импорт JSON и восстановление исходных параметров"):
        uploaded = st.file_uploader("Конфигурация JSON", type="json")
        if st.button("Импортировать конфигурацию", disabled=uploaded is None, key="import"):
            try:
                if uploaded.size > 100_000:
                    raise ValueError("Файл конфигурации должен быть меньше 100 КБ.")
                loaded = load_configuration(uploaded.getvalue().decode("utf-8-sig"))
                # Применяем до создания виджетов следующего прохода.
                st.session_state.pending_configuration = loaded
                st.rerun()
            except (ValueError, UnicodeError) as error:
                st.error(str(error))
        st.button("Восстановить исходные параметры", key="reset", on_click=set_configuration,
                  args=load_configuration((ROOT / "data/default_classes.json").read_text(encoding="utf-8")))

with analytics_tab:
    st.subheader("Что показали бои")
    if experiment:
        c1, c2, c3 = st.columns(3)
        c1.metric("Средняя длительность", f"{summary['mean_duration']:.2f} с")
        c2.metric("Средний суммарный урон", f"{summary['mean_total_damage']:.2f}")
        c3.metric("Средний HP победителя", "—" if summary["mean_winner_hp"] is None else f"{summary['mean_winner_hp']:.2f}")
        c1, c2 = st.columns(2)
        c1.plotly_chart(duration_chart(experiment), width="stretch", key="duration")
        c2.plotly_chart(damage_chart(experiment), width="stretch", key="damage")
        st.plotly_chart(stats_chart(experiment.classes), width="stretch", key="analytics_stats")
        stats_table = pd.DataFrame(summary["fighters"]).T.rename(columns={
            "wins": "Победы", "win_rate": "Доля побед", "win_rate_ci95": "95% ДИ",
            "mean_damage": "Средний урон", "mean_attacks": "Средние атаки", "total_attacks": "Всего атак",
            "critical_hits": "Всего критов", "observed_crit_rate": "Частота критов",
            "mean_remaining_hp": "Средний HP", "damage_per_attack": "Урон/атака", "aggregate_dps": "Урон/с",
        })
        st.dataframe(stats_table, width="stretch")
        for line in explain(experiment):
            st.write(line)
        st.caption("Доли побед рассчитаны от всех боёв, включая ничьи. 95% ДИ — интервал Уилсона; "
                   "он описывает случайную погрешность этой модели, а не достоверность её игровых правил.")
        previous = st.session_state.get("previous")
        if previous and tuple(c.name for c in previous.classes) == tuple(c.name for c in experiment.classes):
            st.plotly_chart(comparison_chart(previous, experiment), width="stretch", key="previous_compare")
            st.caption(f"Предыдущий: {len(previous.battles)} боёв, seed {previous.seed}. "
                       f"Текущий: {len(experiment.battles)} боёв, seed {experiment.seed}.")
    else:
        st.info("Запустите эксперимент, чтобы увидеть статистику и объяснения.")

with balance_tab:
    st.subheader("Подбор баланса по измерениям")
    st.write("Поиск меняет одну характеристику за раз на 5, 10, 20 или 35%. "
             "Сначала проверяются варианты по 300 боёв, затем до шести лучших разных параметров — "
             "по 1000 боёв на отдельном seed. Показываются до двух подтверждённых улучшений.")
    st.caption("Цель: 45–55% побед для каждого класса и не более 5% ничьих. "
               "Рейтинг = |доля побед A − доля побед B| + доля ничьих; меньше — лучше.")
    if st.button("Найти варианты баланса", disabled=experiment is None, key="find_balance", type="primary"):
        bar = st.progress(0.0, text="Проверка вариантов…")
        st.session_state.balance = find_balance(experiment, progress=lambda p: bar.progress(p, text="Проверка вариантов…"))
        bar.empty()
    search = st.session_state.get("balance")
    if search:
        st.info(search.message)
        st.caption(f"Проверено вариантов: {search.candidates_tested}; на отдельной выборке: {search.validation_candidates}. "
                   f"Поисковый seed: {search.search_baseline.seed}; проверочный: {search.validation_baseline.seed}.")
        for i, proposal in enumerate(search.proposals, 1):
            with st.container(border=True):
                name = proposal.classes[proposal.fighter_index].name
                st.markdown(f"### Вариант {i} · {name}")
                st.write(f"{LABELS[proposal.field]}: **{proposal.old_value:g} → {proposal.new_value:g}**")
                checked = summarize(proposal.validation)
                st.write(" · ".join(f"{n}: {p['win_rate']:.1%} побед" for n, p in checked["fighters"].items())
                         + f" · Ничьи: {checked['draw_rate']:.1%}")
                st.caption(f"Проверка: {checked['battles']} боёв. Улучшение рейтинга: {proposal.improvement:.3f}. "
                           "Оценка на отдельной выборке не является гарантией для новых запусков.")
                st.plotly_chart(comparison_chart(search.validation_baseline, proposal.validation), width="stretch", key=f"proposal_compare_{i}")
                st.button(f"Применить вариант {i}", key=f"apply_{i}", on_click=apply_proposal, args=(proposal,))
        st.caption("Графики сравнивают исходную и изменённую конфигурации на одинаковом проверочном seed. "
                   "Два предложения — альтернативы: их совместный эффект не проверялся.")

with log_tab:
    st.subheader("Один бой под микроскопом")
    if experiment:
        battle_number = st.number_input("Номер боя", min_value=1, max_value=len(experiment.battles),
                                        value=1, step=1, key=f"battle_number_{len(experiment.battles)}")
        result = experiment.replay(int(battle_number) - 1)
        st.write(f"Результат: **{result.winner or 'Ничья'}** · {result.duration:.3f} с · "
                 f"{result.total_attacks} атак · seed `{result.seed}`")
        st.plotly_chart(hp_chart(experiment, int(battle_number) - 1), width="stretch", key="hp_log")
        st.dataframe(battle_log_dataframe(result).rename(columns={
            "time": "Время, с", "attacker": "Атакующий", "target": "Цель", "raw_damage": "Расчётный урон",
            "damage": "Снято HP", "critical": "Крит", "target_hp": "HP цели", "hp_a": "HP класса A", "hp_b": "HP класса B",
        }), width="stretch", hide_index=True)
        st.download_button("Скачать журнал CSV", battle_log_csv(result), f"battle_{battle_number}.csv", "text/csv")
    else:
        st.info("После эксперимента здесь можно просмотреть и скачать любой бой.")

with export_tab:
    st.subheader("Данные для отчёта")
    st.download_button("Конфигурация классов JSON", configuration_json(st.session_state.classes, st.session_state.settings),
                       "classes.json", "application/json")
    if experiment:
        st.download_button("Все бои CSV", experiment_csv(experiment), "experiment.csv", "text/csv")
        st.download_button("Результаты и параметры JSON", results_json(experiment), "experiment.json", "application/json")
        search = st.session_state.get("balance")
        if search:
            st.download_button("Проверочная исходная серия JSON", results_json(search.validation_baseline),
                               "validation_baseline.json", "application/json")
            for i, p in enumerate(search.proposals, 1):
                st.download_button(f"Проверка варианта {i} JSON", results_json(p.validation),
                                   f"proposal_{i}.json", "application/json")
        st.dataframe(experiment.dataframe().head(100), width="stretch", hide_index=True)
        st.caption("Предпросмотр: первые 100 боёв. CSV и JSON содержат все бои и точные значения; "
                   "округление используется только при отображении. CSV — UTF-8 с BOM для Excel.")

st.divider()
st.caption("Game Battle Balance Simulator · событийная модель дуэли · локальные вычисления · Python / Streamlit")
