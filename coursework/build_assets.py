"""Печатные схемы и графики по сохранённым данным; исходный проект не меняется."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import sys
import tempfile

extra = Path(os.environ.get("COURSEWORK_PYTHON_LIBS", str(Path(tempfile.gettempdir()) / "codex-coursework-libs")))
if extra.exists():
    sys.path.insert(0, str(extra))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "assets"
BLUE, RED = "#315989", "#91475e"
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":11, "axes.spines.top":False,
                     "axes.spines.right":False, "svg.fonttype":"none", "figure.facecolor":"white"})


def finish(fig, stem):
    fig.savefig(OUT / f"{stem}.png", dpi=300, bbox_inches="tight", pad_inches=0.1)
    fig.savefig(OUT / f"{stem}.svg", bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)


def box(ax, x, y, text, w=0.60, h=0.065, decision=False):
    if decision:
        patch = Polygon([(x-w/2,y),(x,y+h/2),(x+w/2,y),(x,y-h/2)],
                        facecolor="white",edgecolor="black",linewidth=1)
    else:
        patch = FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle="round,pad=0.003,rounding_size=0.009",
                               facecolor="#f6f6f6",edgecolor="black",linewidth=1)
    ax.add_patch(patch)
    ax.text(x,y,text,ha="center",va="center",fontsize=10)


def arrow(ax, a, b, label=None, curved=None):
    ax.annotate("",xy=b,xytext=a,arrowprops=dict(arrowstyle="->",lw=1, color="black",
                connectionstyle=curved or "arc3,rad=0"))
    if label:
        ax.text((a[0]+b[0])/2+0.01,(a[1]+b[1])/2+0.007,label,fontsize=9,
                bbox=dict(facecolor="white",edgecolor="none",pad=0.4))


def canvas(height):
    fig,ax=plt.subplots(figsize=(6.3,height))
    ax.set(xlim=(-.02,1.02),ylim=(-.02,1.02)); ax.axis("off")
    fig.subplots_adjust(left=0.01,right=0.99,bottom=0.01,top=0.99)
    return fig,ax


def diagrams():
    fig,ax=canvas(3.2)
    for y,t in [(0.88,"Пользователь: параметры, N, seed"),(0.65,"Представление: app.py и charts.py"),
                (0.40,"Вычисления: simulation, analytics, balancing"),(0.16,"Предметная модель: engine.py и models.py")]:
        box(ax,.5,y,t,w=.91,h=.13)
    for top,bot in [(.815,.715),(.585,.465),(.335,.225)]: arrow(ax,(.5,top),(.5,bot))
    finish(fig,"architecture")
    fig,ax=canvas(3.6)
    pos={"app.py":(.5,.91),"balancing.py":(.20,.67),"analytics.py":(.79,.67),
         "simulation.py":(.5,.45),"engine.py":(.5,.23),"models.py":(.5,.05)}
    for name,(x,y) in pos.items():box(ax,x,y,name,w=.30,h=.10)
    for a,b in [("app.py","balancing.py"),("app.py","analytics.py"),("app.py","simulation.py"),
                ("balancing.py","simulation.py"),("balancing.py","analytics.py"),
                ("analytics.py","simulation.py"),("simulation.py","engine.py"),("engine.py","models.py")]:
        x,y=pos[a]; X,Y=pos[b]
        if y==Y:arrow(ax,(x+.15,y),(X-.15,Y))
        else:arrow(ax,(x,y-.05),(X,Y+.05))
    finish(fig,"modules")
    fig,ax=canvas(5.5)
    items=[(.96,"Начало: проверить классы и seed",False),(.85,"HP > 0 у обоих?",True),
           (.73,"Вычислить tA, tB; t = min(tA, tB)",False),(.61,"t > лимита + 10⁻⁹?",True),
           (.49,"Задать порядок атак; при равенстве — случайно",False),
           (.37,"Для живых: рассчитать урон, снять HP",False),
           (.25,"Обновить счётчики; при необходимости — журнал",False),(.08,"Вернуть победителя или ничью и статистику",False)]
    for y,t,d in items:box(ax,.46,y,t,w=.72 if not d else .58,h=.08,decision=d)
    for ya,yb in [(.92,.89),(.81,.77),(.69,.65),(.57,.53),(.45,.41),(.33,.29)]:arrow(ax,(.46,ya),(.46,yb))
    ax.text(.49,.79,"да",fontsize=9); ax.text(.49,.55,"нет",fontsize=9)
    arrow(ax,(.17,.85),(.025,.85),"нет"); arrow(ax,(.025,.85),(.025,.08)); arrow(ax,(.025,.08),(.10,.08))
    arrow(ax,(.75,.61),(.96,.61),"да"); arrow(ax,(.96,.61),(.96,.08)); arrow(ax,(.96,.08),(.82,.08))
    arrow(ax,(.46,.21),(.46,.17)); arrow(ax,(.46,.17),(.88,.17)); arrow(ax,(.88,.17),(.88,.85)); arrow(ax,(.88,.85),(.75,.85))
    finish(fig,"battle_flow")
    fig,ax=canvas(3.8)
    for y,t,d in [(.94,"Проверить N, seed, пару классов",False),(.78,"Создать master Random(seed); i = 0",False),
                  (.62,"i < N?",True),(.45,"Получить seed боя; simulate_battle без журнала",False),
                  (.29,"Сохранить результат; i += 1; обновить прогресс",False),(.08,"Вернуть Experiment",False)]:
        box(ax,.47,y,t,w=.76 if not d else .44,h=.09,decision=d)
    for a,b in [(.895,.825),(.735,.665),(.575,.495),(.405,.335)]:arrow(ax,(.47,a),(.47,b))
    ax.text(.49,.55,"да",fontsize=9)
    arrow(ax,(.69,.62),(.94,.62),"нет");arrow(ax,(.94,.62),(.94,.08));arrow(ax,(.94,.08),(.85,.08))
    arrow(ax,(.47,.245),(.05,.245));arrow(ax,(.05,.245),(.05,.62));arrow(ax,(.05,.62),(.25,.62))
    finish(fig,"mass_flow")
    fig,ax=canvas(4.0)
    texts=["Исходный Experiment и два контрольных seed", "Поисковый контроль 300; проверочный — 1000",
           "Обе серии сбалансированы?", "Определить лидера; сформировать до 48 изменений",
           "Симулировать каждый вариант по 300 боёв",
           "Оставить улучшения; выбрать ≤ 6 параметров", "Проверить выбранные варианты по 1000 боёв",
           "Сравнить с проверочным контролем; выбрать ≤ 2",
           "Вернуть предложения или сообщение\nоб отсутствии необходимости / улучшения"]
    ys=np.linspace(.94,.06,len(texts))
    for i,(y,t) in enumerate(zip(ys,texts)):
        box(ax,.46,float(y),t,w=.80 if i!=2 else .66,h=(.085 if i==8 else .075) if i!=2 else .10,decision=i==2)
    for i,(a,b) in enumerate(zip(ys,ys[1:])):
        arrow(ax,(.46,float(a)-(.05 if i==2 else .038)),(.46,float(b)+(.05 if i==1 else .038)))
    ax.text(.48,.655,"нет",fontsize=9)
    arrow(ax,(.79,float(ys[2])),(.96,float(ys[2])),"да")
    arrow(ax,(.96,float(ys[2])),(.96,.06));arrow(ax,(.96,.06),(.86,.06))
    finish(fig,"balance_flow")


def data_charts():
    reports=ROOT/"reports"
    base=json.loads((reports/"baseline.json").read_text(encoding="utf-8"))
    after=json.loads((reports/"after.json").read_text(encoding="utf-8"))
    for data,stem in [(base,"wins_before"),(after,"wins_after")]:
        s=data["summary"]; fig,ax=plt.subplots(figsize=(6.3,2.7))
        names=list(s["fighters"])+["Ничья"]
        ys=[v["win_rate"]*100 for v in s["fighters"].values()]+[s["draw_rate"]*100]
        bars=ax.bar(names,ys,color=[BLUE,RED,"#888888"],width=.5)
        for b,y in zip(bars,ys):ax.text(b.get_x()+b.get_width()/2,y+2,f"{y:.1f}%".replace(".",","),ha="center")
        ax.set_ylim(0,112);ax.set_ylabel("Доля исходов, %");ax.grid(axis="y",alpha=.2);ax.set_axisbelow(True)
        ax.text(.99,.97,f"N = 1000; seed = {s['seed']}",transform=ax.transAxes,ha="right",va="top",fontsize=9)
        fig.tight_layout(); finish(fig,stem)
    fig,ax=plt.subplots(figsize=(6.3,3.2));x=np.arange(2);width=.32
    for i,name in enumerate(base["summary"]["fighters"]):
        ps=[d["summary"]["fighters"][name] for d in (base,after)]
        values=[p["win_rate"]*100 for p in ps]
        errs=np.array([[(p["win_rate"]-p["win_rate_ci95"][0])*100,
                        (p["win_rate_ci95"][1]-p["win_rate"])*100] for p in ps]).T
        ax.bar(x+(i-.5)*width,values,width,label=name,color=(BLUE,RED)[i],yerr=errs,capsize=4)
    ax.axhspan(45,55,color="#dddddd",alpha=.7,label="Цель: 45–55%")
    ax.set_xticks(x,["До изменения","После изменения"]);ax.set_ylabel("Победы, %; 95% ДИ")
    ax.set_ylim(0,113);ax.legend(loc="upper right",fontsize=9);ax.grid(axis="y",alpha=.2);ax.set_axisbelow(True)
    fig.tight_layout();finish(fig,"comparison")
    fig,ax=plt.subplots(figsize=(6.3,3.0))
    for data,label,color in [(base,"До",BLUE),(after,"После",RED)]:
        ax.hist([r["duration"] for r in data["battles"]],bins=np.arange(4.5,15,.5),
                alpha=.55,color=color,label=label,edgecolor="white")
    ax.set_xlabel("Продолжительность, с");ax.set_ylabel("Количество боёв");ax.legend();ax.grid(axis="y",alpha=.2)
    ax.set_axisbelow(True);fig.tight_layout();finish(fig,"duration_hist")
    with (reports/"baseline_battle_1.csv").open(encoding="utf-8-sig",newline="") as f:rows=list(csv.DictReader(f))
    fig,ax=plt.subplots(figsize=(6.3,3.1))
    for key,hp,name,color in [("hp_a",1200,"Воин",BLUE),("hp_b",850,"Ассасин",RED)]:
        ax.step([0]+[float(r["time"]) for r in rows],[hp]+[float(r[key]) for r in rows],where="post",label=name,color=color,lw=1.6)
    ax.set_xlabel("Время, с");ax.set_ylabel("Оставшееся здоровье, HP");ax.legend();ax.grid(alpha=.2)
    fig.tight_layout();finish(fig,"health_battle")


def main():
    OUT.mkdir(exist_ok=True)
    diagrams();data_charts()
    print("Created 10 diagrams/charts as PNG and SVG")

if __name__=="__main__":main()
