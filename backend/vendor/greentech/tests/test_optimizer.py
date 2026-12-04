"""Доп. проверки: сверка с полным перебором, правила равенства, валидация.
python test_optimizer.py"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import random
from fractions import Fraction

from optimizer import (Dispatcher, InputError, optimize_fleet, optimize_fleet_bruteforce,
                       parse_points, load_json, _key)


def random_points(rng, n):
    return [{"id": chr(65 + i), "fill_pct": rng.choice([50, 84, 85, 90, 100]),
             "mass_kg": rng.randint(1, 12), "time_min": rng.randint(1, 12)} for i in range(n)]


def test_vs_bruteforce(trials=2500):
    rng = random.Random(2026)
    for _ in range(trials):
        k = rng.randint(1, 3)
        n = rng.randint(0, {1: 10, 2: 8, 3: 6}[k])
        pts = parse_points(random_points(rng, n))
        caps = [None if rng.random() < 0.1 else (Fraction(rng.randint(0, 30)), Fraction(rng.randint(0, 30)))
                for _ in range(k)]
        a, b = optimize_fleet(pts, caps), optimize_fleet_bruteforce(pts, caps)
        assert a == b, (pts, caps, a, b)
        for kk, c in enumerate(caps):
            mine = [p for p in pts if a.get(p.id) == kk]
            if c is None:
                assert not mine
            else:
                assert sum(p.mass for p in mine) <= c[0] and sum(p.time for p in mine) <= c[1]
    print(f"ok  оптимизатор = полный перебор (пропустить / машина 1..N) на {trials} случайных сменах, N = 1–3")


def test_tiebreak():
    one = [(Fraction(5), Fraction(5))]
    pts = parse_points([{"id": "B", "fill_pct": 90, "mass_kg": 5, "time_min": 5},
                        {"id": "A", "fill_pct": 90, "mass_kg": 5, "time_min": 5}])
    assert list(optimize_fleet(pts, one)) == ["A"]
    pts = parse_points([{"id": "X", "fill_pct": 85, "mass_kg": 1, "time_min": 1},
                        {"id": "Y", "fill_pct": 84.99, "mass_kg": 9, "time_min": 1}])
    assert list(optimize_fleet(pts, [(Fraction(9), Fraction(9))])) == ["X"]
    pts = parse_points([{"id": "A", "fill_pct": 10, "mass_kg": 5, "time_min": 9},
                        {"id": "B", "fill_pct": 10, "mass_kg": 5, "time_min": 3}])
    assert list(optimize_fleet(pts, [(Fraction(5), Fraction(20))])) == ["B"]
    print("ok  правила равенства и порог 85% включительно")


def test_any_number_of_vehicles():
    shift = load_json(paths.ROOT / "data" / "shift_fleet.json")
    shift["vehicles"].append({"id": "V3", "mass_kg": 10, "time_min": 10})
    d = Dispatcher.from_shift(shift)
    assert d.result["selected"] == ["A", "B", "C", "D"] and d.result["mass_kg"] == 85
    d.set_vehicles([{"id": "V1", "mass_kg": 100, "time_min": 100}])
    assert d.result["selected"] == ["A", "B", "C", "D"] and len(d.result["vehicles"]) == 1
    print("ok  число машин и их лимиты меняются из данных (3 машины → 1 машина)")


def test_validation_keeps_last_result():
    d = Dispatcher.from_shift(load_json(paths.ROOT / "data" / "shift_fleet.json"))
    before = d.result
    bad = [
        (lambda: d.set_points([{"id": "A", "fill_pct": 90, "mass_kg": 1, "time_min": 1}] * 2), "повтор ID"),
        (lambda: d.set_points([{"id": "A", "fill_pct": 101, "mass_kg": 1, "time_min": 1}]), "0–100"),
        (lambda: d.set_points([{"id": "A", "fill_pct": 90, "mass_kg": 0, "time_min": 1}]), "масса"),
        (lambda: d.set_points([{"id": "A", "fill_pct": 90, "mass_kg": 1, "time_min": -5}]), "время"),
        (lambda: d.set_limits("V2", mass_kg=-1), "отрицательным"),
        (lambda: d.set_limits("V9", mass_kg=1), "нет машины"),
        (lambda: d.set_vehicles([{"id": "V1", "mass_kg": 1, "time_min": 1}] * 2), "повтор ID машины"),
        (lambda: d.set_vehicles([]), "хотя бы одна"),
    ]
    for fn, msg in bad:
        try:
            fn()
        except InputError as e:
            assert any(msg in m for _, m in e.errors), (msg, e.errors)
        else:
            raise AssertionError(f"не отклонено: {msg}")
        assert d.result is before
    d.mark_served("A")
    after = d.result
    for fn, msg in [(lambda: d.set_vehicles([{"id": "V2", "mass_kg": 50, "time_min": 50}]), "нельзя убрать машину V1"),
                    (lambda: d.set_points([p for p in d.raw_points if p["id"] != "A"]), "нельзя удалить выполненную")]:
        try:
            fn()
        except InputError as e:
            assert any(msg in m for _, m in e.errors), (msg, e.errors)
        else:
            raise AssertionError(msg)
        assert d.result is after
    print("ok  ошибки ввода отклоняются с указанием поля, последний корректный план сохраняется")


if __name__ == "__main__":
    test_vs_bruteforce()
    test_tiebreak()
    test_any_number_of_vehicles()
    test_validation_keeps_last_result()
