"""Проверка самого стресс-теста: в копии optimizer.py вносится по одной ошибке,
тест должен поймать каждую.  python mutation_test.py"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).parent
TMP = tempfile.mkdtemp()
src = open(paths.ROOT / "core" / "optimizer.py", encoding="utf-8").read()
M = {
 "M1 порог срочности > вместо >=": ("points.append(Point(pid, mass, time, fill, fill >= thr,", "points.append(Point(pid, mass, time, fill, fill > thr,"),
 "M2 алфавит в обратную сторону": ("        ids = sorted(assign)\n        return (-u, -m, t, ids", "        ids = sorted(assign, reverse=True)\n        return (-u, -m, t, ids"),
 "M3 отсечение по оценке при равенстве (>=)": ("(-ub_u, -ub_m) > b[:2]", "(-ub_u, -ub_m) >= b[:2]"),
 "M4 время максимизируется": ("return (-u, -m, t, ids", "return (-u, -m, -t, ids"),
 "M5 выполненные не вычитаются из лимита": ("caps.append(None if blocked else (v.mass_cap - um, v.time_cap - ut))", "caps.append(None if blocked else (v.mass_cap, v.time_cap))"),
 "M6 превышение не блокирует машину": ("blocked = om > 0 or ot > 0", "blocked = False"),
 "M7 блокировка уже при равенстве": ("blocked = om > 0 or ot > 0", "blocked = um >= v.mass_cap or ut >= v.time_cap"),
 "M8 точное заполнение запрещено (<)": ("            if x[1] <= mc and x[2] <= tc:\n                if level", "            if x[1] < mc and x[2] < tc:\n                if level"),
 "M9 причина «масса» при равенстве": ('if pm + p.mass > v.mass_cap: r.append("mass")', 'if pm + p.mass >= v.mass_cap: r.append("mass")'),
 "M10 номер машины в ничьей наоборот": ("[assign[i] for i in ids])\n\n    def consider", "[-assign[i] for i in ids])\n\n    def consider"),
 "M11 отсечение по времени при равенстве (>=)": ("if lb_t > b[2]:", "if lb_t >= b[2]:"),
 "M12 симметрия без проверки остатков": ("if (mc, tc) in seen:", "if seen:"),
 "M13 оценка срочных занижена на 1": ("if acc + x[1] > tot_m: break", "if acc + x[1] >= tot_m: break"),
 "M14 дробный рюкзак без дробной части": ("frac += x[1] * T // x[2]; T = 0", "T = 0"),
 "M15 оценка массы по машине занижена": ("pv_m += min(rm, f)", "pv_m += min(rm, f) * 9 // 10"),
 "M16 симметрия при «умном» порядке": ("if level >= 2 and not smart:", "if level >= 2:"),
}
for name, (a, b) in M.items():
    assert src.count(a) == 1, (name, src.count(a))
    path = str(Path(TMP) / f"{name.split()[0]}.py")
    open(path, "w", encoding="utf-8").write(src.replace(a, b))
    caught = []
    for extra in ([], ["--ties"]):
        r = subprocess.run([sys.executable, str(HERE / "stress_test.py"), "1500", "11", *extra, "--impl", path],
                           capture_output=True, text=True, cwd=HERE)
        errs = [l.strip() for l in r.stdout.splitlines() if "ОШИБКА" in l or "падений: " in l and not l.strip().endswith(": 0")]
        caught.append(r.returncode != 0)
        if r.returncode: first = errs[:2]
    print(f"{'ПОЙМАН ' if any(caught) else 'ПРОПУЩЕН'} {name}: " + ("; ".join(first) if any(caught) else ""))
