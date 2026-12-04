"""Пример backend: эндпоинты поверх core/api.py + хранение последнего корректного плана в SQLite.

    pip install fastapi uvicorn
    uvicorn examples.fastapi_app:app --port 8000          # из корня репозитория
    python tests/smoke_test.py --url http://localhost:8000 --stateful
"""
import json
import sqlite3
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Body, FastAPI
from fastapi.responses import JSONResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import api  # noqa: E402

DB = Path(__file__).resolve().parents[1] / "greentech.db"


def db():
    c = sqlite3.connect(DB)
    c.execute("""create table if not exists plans(
                   shift_id text primary key, shift text not null, plan text not null,
                   updated_at text default current_timestamp)""")
    return c


@asynccontextmanager
async def lifespan(app):
    api.warmup()                       # загрузить нейросеть до первого запроса (иначе первый крупный расчёт +2–5 с)
    yield


app = FastAPI(title="GreenTech dispatcher", lifespan=lifespan)


def reply(r):                          # ok=false → 422, тело то же
    return JSONResponse(r, status_code=200 if r.get("ok") else 422)


# ---- расчёты без хранения: тело {"shift": {...}, ...}, ответ — ровно то, что вернула функция api

@app.post("/validate")
def validate(body: dict = Body(...)):
    return reply(api.validate(body.get("shift")))


@app.post("/plan")
def plan(body: dict = Body(...)):
    return reply(api.plan(body.get("shift"), body.get("previous_plan")))


@app.post("/compare-modes")
def compare_modes(body: dict = Body(...)):
    return reply(api.compare_modes(body.get("shift")))


@app.post("/restore")
def restore(body: dict = Body(...)):
    return reply(api.restore(body.get("shift"), body.get("point_id"), body.get("previous_plan")))


@app.post("/risk")
def risk(body: dict = Body(...)):
    opts = {k: body[k] for k in ("scenarios", "seed", "time_cv", "mass_rel_error", "traffic_common_share") if k in body}
    return reply(api.risk(body.get("shift"), body.get("plan"), **opts))


# ---- смена с хранением: последний корректный план не теряется при ошибочном вводе

@app.post("/shifts/{shift_id}/plan")
def plan_and_store(shift_id: str, body: dict = Body(...)):
    with db() as c:
        row = c.execute("select plan from plans where shift_id = ?", (shift_id,)).fetchone()
        last = json.loads(row[0]) if row else None
        r = api.plan(body.get("shift"), previous_plan=last)      # previous_plan → поле lost_urgent
        if not r["ok"]:
            # ввод с ошибкой: ничего не перезаписываем, возвращаем ошибки и последний корректный план
            return JSONResponse({**r, "last_valid_plan": last}, status_code=422)
        c.execute("""insert into plans(shift_id, shift, plan) values (?, ?, ?)
                     on conflict(shift_id) do update set shift = excluded.shift, plan = excluded.plan,
                     updated_at = current_timestamp""",
                  (shift_id, json.dumps(body["shift"], ensure_ascii=False), json.dumps(r, ensure_ascii=False)))
        return r


@app.get("/shifts/{shift_id}/plan")
def last_plan(shift_id: str):
    with db() as c:
        row = c.execute("select plan, updated_at from plans where shift_id = ?", (shift_id,)).fetchone()
    if not row:
        return JSONResponse({"ok": False, "errors": [{"field": "shift_id", "message": "плана ещё нет"}]}, status_code=404)
    return {**json.loads(row[0]), "stored_at": row[1]}
