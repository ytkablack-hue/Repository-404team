"""Расчёт плана для любой смены из JSON.

  python plan.py data/shift_fleet.json
  python plan.py my_shift.json --json      # полный результат в JSON (вход сохранён рядом)

Формат смены: urgent_threshold_pct, vehicles [{id, mass_kg, time_min}],
points [{id, fill_pct, mass_kg, time_min, ...}], необязательно served {vehicle_id: [point_id]}.
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import json
import sys

from optimizer import Dispatcher, InputError, load_json
from run_checks import describe

if __name__ == "__main__":
    try:
        d = Dispatcher.from_shift(load_json(sys.argv[1]))
    except InputError as e:
        print("Ошибка ввода, исправьте поля:")
        for f, m in e.errors:
            print(f"  {f}: {m}")
        sys.exit(2)
    if "--json" in sys.argv:
        print(json.dumps(d.result, ensure_ascii=False, indent=2))
    else:
        print(describe(dict(d.result)).replace("\n      ", "\n"))
