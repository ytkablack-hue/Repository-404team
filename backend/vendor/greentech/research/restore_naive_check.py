"""Почему нужен полный проход по точкам излома: двоичный поиск и «точка просто влезает»
сверяются с независимым перебором на 400 случайных сменах; плюс частота немонотонности.
  python restore_naive_check.py"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))
import paths  # noqa: F401,E402 — подключает core/, experiments/, nn/, research/, tests/
import sys, random
pass
import prove_restore as PR, restore as R
from optimizer import Dispatcher
from fractions import Fraction
# 1) сколько случайных смен с немонотонностью по одной оси
rng = random.Random(3); nm = tot = 0
orig_one = R.Restorer.one_dim
def bisect_one(self, vid, axis):   # мутант: двоичный поиск по точкам излома
    bm, bt = self.breakpoints(vid); c = bt if axis == "time" else bm
    if not any(self.hit(vid, *((0, x) if axis == "time" else (x, 0))) for x in c[-1:]):
        return {"delta": None, "below": [], "checked": 0, "saturation": c[-1]}
    lo, hi = 0, len(c) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if self.hit(vid, *((0, c[mid]) if axis == "time" else (c[mid], 0))): hi = mid
        else: lo = mid + 1
    return {"delta": c[lo], "below": [], "checked": 0}
def fits_one(self, vid, axis):     # мутант: «точка просто влезает» в текущий план машины
    v = next(x for x in self.d.res if False) if False else None
    res = self.d.result; g = next(x for x in res["vehicles"] if x["id"] == vid)
    p = self.pts[self.pid]
    need_m = max(0, Fraction(str(g["mass_kg"])) + p.mass - Fraction(str(g["limits"]["mass_kg"])))
    need_t = max(0, Fraction(str(g["time_min"])) + p.time - Fraction(str(g["limits"]["time_min"])))
    if axis == "time": d = need_t if need_m == 0 else None
    else: d = need_m if need_t == 0 else None
    return {"delta": d, "below": [], "checked": 0, "saturation": 0}
for name, f in (("верный", orig_one), ("двоичный поиск", bisect_one), ("просто влезает", fits_one)):
    R.Restorer.one_dim = f
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fails = PR.random_check(400)
    print(f"{name:16s}: расхождений с перебором в {fails} из 400 смен")
R.Restorer.one_dim = orig_one
# немонотонность
rng = random.Random(3); cnt = n = 0
import itertools
orig_check = PR.check
def count_check(d, pid, verbose=False):
    global cnt, n
    st = {"urgent_threshold_pct": d.threshold, "vehicles": d.raw_vehicles, "points": d.raw_points, "served": d.served}
    o = PR.Oracle(st)
    for v in d.raw_vehicles:
        H, mm, mt = o.grid(v["id"], pid); n += 1
        for axis in ("t", "m"):
            line = [((0, x) in H) if axis == "t" else ((x, 0) in H) for x in range((mt if axis == "t" else mm) + 1)]
            if True in line and False in line[line.index(True):]:
                cnt += 1; break
    return []
PR.check = count_check
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    PR.random_check(400)
print(f"немонотонность по одной оси встретилась в {cnt} из {n} пар (смена, машина)")
