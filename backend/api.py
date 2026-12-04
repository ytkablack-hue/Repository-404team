import json
import os
import sqlite3
from threading import BoundedSemaphore
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from .models import MAX_FREE_POINTS, CompleteRequest, CompletedVisit, RecoveryRequest, ResetRequest, Shift, Truck
from .planning import OptimizerUnavailable, make_plan, optimizer_status, team_solver
from .storage import Conflict, Store
from .recovery import recovery

ROOT = Path(__file__).resolve().parents[1]


def initial(mode="single"):
    shift = Shift.model_validate_json((ROOT / "data/official.json").read_text(encoding="utf-8"))
    if mode == "fleet":
        shift.trucks = [Truck(id="M1", mass_limit=30, time_limit=20),
                        Truck(id="M2", mass_limit=45, time_limit=35)]
    return shift


def create_app(db_path=None, solver=team_solver):
    app = FastAPI(title="EcoDispatch Backend", version="0.1.0")
    store = Store(db_path or os.environ.get("ECODISPATCH_DB", "ecodispatch.sqlite3"))
    # ponytail: one bounded CPU calculation per local app; use multiple worker
    # processes only if independent concurrent calculation throughput is needed.
    calculation_slot = BoundedSemaphore(1)

    @app.exception_handler(RequestValidationError)
    async def validation(_, exc):
        return JSONResponse(status_code=422, content={"detail": [
            {key: error[key] for key in ("loc", "msg", "type")}
            for error in exc.errors()]})

    @app.exception_handler(Conflict)
    async def conflict(_, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(OptimizerUnavailable)
    async def unavailable(_, exc):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(sqlite3.Error)
    async def storage_error(_, exc):
        return JSONResponse(status_code=503, content={"detail": "SQLite unavailable; retry the request. No successful write was confirmed."})

    def compute(action):
        if not calculation_slot.acquire(blocking=False):
            raise HTTPException(503, "Calculation already running; retry after it finishes")
        try:
            return action()
        except OptimizerUnavailable:
            raise
        except ValueError as exc:
            raise HTTPException(502, f"Invalid optimizer result: {exc}") from exc
        except Exception as exc:
            raise HTTPException(502, "Optimizer calculation failed; saved shift unchanged") from exc
        finally:
            calculation_slot.release()

    def calculate(shift):
        return compute(lambda: make_plan(shift, solver))

    def load():
        saved = store.read()
        if saved is None:
            raise HTTPException(404, "No saved shift; POST /api/shift/reset first")
        return saved

    def saved_shift(saved):
        try:
            return Shift.model_validate(saved["shift"])
        except ValidationError as exc:
            raise HTTPException(422, [{"loc":["saved_shift",*e["loc"]],"msg":e["msg"],"type":e["type"]}
                                      for e in exc.errors()]) from exc

    def save(shift):
        current = store.read()
        if (current["shift"]["version"] if current else 0) != shift.version:
            raise Conflict("version: stale state, reload GET /api/shift")
        return store.write(shift.version, {"shift": shift.model_dump(), "plan": calculate(shift)})

    @app.get("/api/health")
    def health():
        return {"status": "ok", **optimizer_status(), "contract": "shift-v1", "max_free_points":MAX_FREE_POINTS,"neural":getattr(app.state,"nn_status",None)}

    @app.get("/api/shift")
    def get_shift():
        return load()

    @app.post("/api/shift/reset")
    def reset(request: ResetRequest):
        shift = initial(request.mode)
        shift.version = request.version
        return save(shift)

    @app.put("/api/shift")
    def update(shift: Shift):
        saved = store.read()
        if saved and [v.model_dump() for v in shift.completed] != saved["shift"]["completed"]:
            raise Conflict("completed: history is immutable; use /api/shift/complete")
        if not saved and shift.completed:
            raise Conflict("completed: cannot import history through PUT")
        return save(shift)

    @app.post("/api/shift/complete")
    def complete(request: CompleteRequest):
        saved = load()
        shift = saved_shift(saved)
        if shift.version != request.version:
            raise Conflict("version: stale state")
        if any(v.point_id == request.point_id for v in shift.completed):
            raise Conflict(f"point_id: {request.point_id} already completed")
        if not any(row["truck_id"] == request.truck_id and request.point_id in row["planned"]
                   for row in saved["plan"]["trucks"]):
            raise Conflict("point_id/truck_id: visit is not assigned in the saved plan")
        point = next(p for p in shift.points if p.id == request.point_id)
        shift.completed.append(CompletedVisit(
            point_id=point.id, truck_id=request.truck_id,
            mass=request.actual_mass if request.actual_mass is not None else point.mass,
            time=request.actual_time if request.actual_time is not None else point.time,
            fill=point.fill, sequence=max((v.sequence for v in shift.completed), default=0)+1))
        return save(shift)

    @app.post("/api/plan")
    def plan(shift: Shift):
        return calculate(shift)

    @app.post("/api/recovery")
    def preview_recovery(request: RecoveryRequest):
        saved = load()
        shift = saved_shift(saved)
        if shift.version != request.version:
            raise Conflict("version: stale recovery state, reload GET /api/shift")
        if sum(p.id not in {v.point_id for v in shift.completed} for p in shift.points)>8:
            raise HTTPException(422,"Interactive restore: at most 8 uncompleted points")
        return compute(lambda: recovery(shift, saved["plan"], solver))

    @app.get("/api/experiments")
    def experiments():
        result = ROOT / "docs/backend/experiment/results.json"
        if not result.exists():
            raise HTTPException(503, "A/B/C experiment not run: team optimizer is not integrated")
        return json.loads(result.read_text(encoding="utf-8"))

    app.state.store = store
    app.state.calculate = calculate
    app.state.compute = compute
    return app
