"""Графики без Streamlit: одни и те же фигуры для интерфейса и тестов."""

from dataclasses import asdict

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .analytics import summarize
from .models import CharacterStats, LABELS
from .simulation import Experiment

COLORS = ("#2663BE", "#B63660", "#7A879B")


def style(fig: go.Figure, title: str) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=17)), template="plotly_white",
        font=dict(family="Segoe UI, sans-serif", color="#172B4D", size=13),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=55, b=30), height=340,
        legend_title_text="", colorway=COLORS,
    )
    return fig


def win_chart(experiment: Experiment) -> go.Figure:
    s = summarize(experiment)
    names = [c.name for c in experiment.classes] + ["Ничья"]
    values = [s["fighters"][name]["wins"] for name in names[:2]] + [s["draws"]]
    fig = go.Figure(go.Pie(labels=names, values=values, hole=0.65,
                           marker_colors=COLORS, textinfo="label+percent", sort=False))
    fig.update_layout(annotations=[dict(text=str(s["battles"]), x=0.5, y=0.5,
                                       font_size=26, showarrow=False)])
    return style(fig, "Результат дуэлей")


def stats_chart(classes: tuple[CharacterStats, CharacterStats]) -> go.Figure:
    # Каждая ось нормирована отдельно, чтобы HP не скрывал шанс крита.
    fig = go.Figure()
    fields = list(LABELS)
    labels = [LABELS[f] for f in fields]
    for i, character in enumerate(classes):
        raw = [asdict(character)[f] for f in fields]
        normalized = [v / max(*(getattr(c, f) for c in classes), 1e-12) for f, v in zip(fields, raw)]
        fig.add_trace(go.Scatterpolar(
            r=normalized + normalized[:1], theta=labels + labels[:1],
            customdata=raw + raw[:1], name=character.name, fill="toself",
            line_color=COLORS[i], hovertemplate="%{theta}: %{customdata}<extra>%{fullData.name}</extra>",
        ))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 1], showticklabels=False)))
    return style(fig, "Характеристики · максимум пары = 1")


def duration_chart(experiment: Experiment) -> go.Figure:
    return style(px.histogram(
        experiment.dataframe(), x="duration", nbins=30,
        labels={"duration": "Продолжительность, с"}, color_discrete_sequence=[COLORS[0]],
    ).update_yaxes(title_text="Количество боёв"), "Продолжительность боёв")


def damage_chart(experiment: Experiment) -> go.Figure:
    s = summarize(experiment)
    return style(go.Figure(go.Bar(
        x=list(s["fighters"]), y=[p["mean_damage"] for p in s["fighters"].values()],
        marker_color=COLORS[:2], texttemplate="%{y:.1f}", textposition="auto",
    )).update_yaxes(title_text="Средний фактический урон"), "Урон за бой")


def comparison_chart(before: Experiment, after: Experiment) -> go.Figure:
    fig = go.Figure()
    for i, character in enumerate(before.classes):
        stats = [summarize(e)["fighters"][character.name] for e in (before, after)]
        fig.add_trace(go.Bar(
            name=character.name, x=["До изменения", "После изменения"],
            y=[p["win_rate"] * 100 for p in stats], marker_color=COLORS[i],
            error_y=dict(type="data", symmetric=False,
                         array=[(p["win_rate_ci95"][1] - p["win_rate"]) * 100 for p in stats],
                         arrayminus=[(p["win_rate"] - p["win_rate_ci95"][0]) * 100 for p in stats]),
        ))
    fig.add_hrect(y0=45, y1=55, fillcolor="#548C6E", opacity=0.12, line_width=0)
    fig.update_layout(barmode="group")
    fig.update_yaxes(range=[0, 105], title_text="Доля побед, % · 95% ДИ")
    return style(fig, "Проверка изменения · целевой коридор 45–55%")


def hp_chart(experiment: Experiment, battle_index: int) -> go.Figure:
    result = experiment.replay(battle_index)
    fig = go.Figure()
    for i, c in enumerate(experiment.classes):
        fig.add_trace(go.Scatter(
            x=[0] + [e.time for e in result.events],
            y=[c.hp] + [e.hp_a if i == 0 else e.hp_b for e in result.events],
            name=c.name, mode="lines", line=dict(color=COLORS[i], shape="hv"),
        ))
    fig.update_xaxes(title_text="Время, с")
    fig.update_yaxes(title_text="Здоровье")
    return style(fig, "Ход боя · оставшееся здоровье")
