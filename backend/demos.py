"""Demonstration inputs only. All outputs are calculated by the team's core."""
import json
from pathlib import Path

from .api import initial
from .models import CompletedVisit, Point, Shift, Truck

TITLES={
    "1":("Одна машина", "45 кг / 35 мин: обычный A+D против оптимального B+C."),
    "2":("Две машины", "V1: 30 кг / 20 мин; V2: 45 кг / 35 мин. Ожидается A и B+C."),
    "3":("Поломка и восстановление", "A выполнена. V2: 25 минут → 2 срочные / 65 кг. Восстановление +10 минут → 3 срочные."),
    "4":("Сравнение A/B/C", "Реальная экспериментальная смена exact_sequential_loss: совместное распределение выигрывает у последовательного."),
    "100":("Большая смена · 100 точек", "Тест переключения модели: >40 свободных точек → nn_v2; без PyTorch → heuristic. Оптимальность не гарантируется.")}


def scenario(case):
    if case not in TITLES:raise ValueError("scenario: unknown demonstration")
    shift=initial("single" if case=="1" else "fleet")
    for i,t in enumerate(shift.trucks,1):t.id=f"V{i}"
    if case=="1":shift.trucks[0].mass_limit=45
    if case=="3":
        shift.completed=[CompletedVisit(point_id="A",truck_id="V1",mass=30,time=15,fill=90,sequence=1)]
        shift.trucks[1].time_limit=25
    if case=="4":
        rows=json.loads((Path(__file__).resolve().parents[1]/"data/experiment_sets.json").read_text(encoding="utf-8"))
        shift=Shift.model_validate(next(r["shift"] for r in rows if r["name"]=="exact_sequential_loss"))
        for i,t in enumerate(shift.trucks,1):t.id=f"V{i}"
    if case=="100":
        shift.points=[Point(id=f"P{i:03}",name=f"Контейнер {i+1}",material=("paper","plastic","glass")[i%3],
                            fill=90 if i%3 else 60,mass=3+i%12,time=2+i%9) for i in range(100)]
        shift.trucks=[Truck(id=f"V{i+1}",mass_limit=80,time_limit=60) for i in range(6)]
    title,description=TITLES[case]
    return shift,dict(demo_id=case,title=title,description=description,
                      spatial_note="Учебное размещение и линии назначений; не GPS и не географические маршруты. Время берётся только из условий кейса.")
