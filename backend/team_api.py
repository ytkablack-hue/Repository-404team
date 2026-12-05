"""COIN wire contract over the versioned QA store and archive exact optimizer."""
from datetime import datetime, timezone
from contextvars import ContextVar
from contextlib import asynccontextmanager
from threading import Lock
from pathlib import Path
from typing import Annotated

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from pydantic import Field, ValidationError, model_validator

from .api import create_app, initial
from .core_bridge import SOLVER
from .models import Model, ID, Fill, Positive, Limit, Shift, Truck, Point, CompletedVisit, ResetRequest
from .storage import Conflict
from .storage import Store
from .greenpulse.models import PointIn as SpatialPoint, VehicleIn as SpatialVehicle, CityLayoutIn, RouteStatusIn
from .greenpulse.spatial import ensure_generated_positions, site_descriptor
from .greenpulse.routing import build_routes


class PointIn(SpatialPoint):
    id: ID
    name: ID
    material: ID
    fill_percent: Fill
    mass_kg: Positive
    trip_minutes: Positive
    urgent: bool | None = None
    position: dict[str, float] | None = None  # visual placement is never a planning constraint


class VehicleIn(SpatialVehicle):
    id: ID
    max_mass_kg: Limit
    max_minutes: Limit
    available: bool = True
    position: dict[str, float] | None = None


class TripIn(Model):
    point_id: ID
    vehicle_id: ID
    actual_mass_kg: Positive | None = None
    actual_minutes: Positive | None = None


class TrafficIn(Model):
    point_ids: list[ID]
    delay_minutes: Annotated[float, Field(strict=True, gt=0, le=240, allow_inf_nan=False)]


class LimitsIn(Model):
    vehicle_id: ID
    max_mass_kg: Limit
    max_minutes: Limit


class BreakdownIn(Model):
    vehicle_id: ID
    new_max_minutes: Limit


class ApplyRecovery(Model):
    version: Annotated[int, Field(strict=True, ge=0)]
    dimension: str
    truck_id: ID



def create_team_app(db_path=None):
    app = create_app(db_path)
    app.title = "GreenPulse · 404team integration"
    main_store = app.state.store
    demo_store = Store(str(main_store.path)+".demo.sqlite3")
    workspace = ContextVar("greenpulse_workspace",default="main")
    visual_lock=Lock()

    @asynccontextmanager
    async def lifespan(application):
        from .core_bridge import core
        application.state.nn_status=core().warmup()
        yield
    app.router.lifespan_context=lifespan

    def store():
        return demo_store if workspace.get()=="demo" else main_store

    @app.middleware("http")
    async def select_workspace(request, call_next):
        token=workspace.set("demo" if request.headers.get("X-GreenPulse-Workspace")=="demo" else "main")
        try:return await call_next(request)
        finally:workspace.reset(token)
    # Only the two incompatible COIN paths replace the QA wire contract.
    app.router.routes[:] = [r for r in app.routes if not (
        getattr(r, "path", "") in {"/api/shift", "/api/shift/complete", "/api/shift/reset", "/api/recovery"})]

    @app.exception_handler(ValidationError)
    async def invalid(_, exc):
        return JSONResponse(status_code=422, content={"detail":[{k:e[k] for k in ("loc","msg","type")} for e in exc.errors()]})

    def load():
        saved = store().read()
        if saved is None:
            shift = initial("fleet")
            for i, truck in enumerate(shift.trucks, 1):
                truck.id = f"V{i}"
            try:
                saved = commit(shift, "shift_started", {}, allow_closed=True)
            except Conflict:
                saved = store().read()
        return saved

    def commit(shift, kind, data, *, saved=None, allow_closed=False, state=None, metadata=None):
        previous = saved or store().read()
        ui = dict((previous or {}).get("ui", {}))
        if ui.get("state") == "COMPLETED" and not allow_closed:
            raise Conflict("Смена завершена; начните новую через /api/shift/reset")
        shift = Shift.model_validate(shift.model_dump())
        token = SOLVER.set((metadata or {}).get("solver") or ui.get("solver") or "auto")
        try:
            plan = app.state.calculate(shift)
        finally:
            SOLVER.reset(token)
        events = list(ui.get("events", []))
        events.append(dict(id=shift.version+1, kind=kind, data=data,
                           created_at=datetime.now(timezone.utc).replace(tzinfo=None).isoformat()))
        ui.update(state=state or ("IN_PROGRESS" if shift.completed else "PLANNED"), events=events[-200:])
        if kind=="demo_loaded":
            ui.pop("positions",None);ui.pop("truck_positions",None)
        if metadata:ui.update(metadata)
        saved=store().write(shift.version, dict(shift=shift.model_dump(), plan=plan, ui=ui))
        with visual_lock:
            visual=store().read_visual();visual["route_statuses"]={}
            if kind=="demo_loaded":visual.pop("points",None);visual.pop("vehicles",None)
            store().write_visual(visual)
        return saved

    def editable(saved):
        return Shift.model_validate(saved["shift"])

    def explain_plan(shift, plan):
        """Человекочитаемые причины для экрана: какой лимит помешал каждой отложенной точке
        и почему план пуст. Коды rejection_reasons не меняются (на них опираются тесты)."""
        num = lambda v: f"{float(v):g}"
        pts = {p["id"]: p for p in shift["points"]}
        trucks = {t["id"]: t for t in shift["trucks"]}
        rows = {r["truck_id"]: r for r in plan["trucks"]}
        def blocked(r):
            return float(r.get("excess_mass", 0)) > 0 or float(r.get("excess_time", 0)) > 0
        text = {}
        for d in plan["deferred"]:
            p = pts.get(d["point_id"])
            if p is None:
                continue
            parts = []
            for tid, codes in d["reasons"].items():
                r, t = rows[tid], trucks.get(tid, {})
                why = []
                if not t.get("available", True):
                    why.append("машина недоступна")
                elif blocked(r):
                    why.append("лимит уже превышен выполненными заездами — новые заезды запрещены")
                else:
                    if "mass" in codes:
                        why.append(f"масса: нужно {num(p['mass'])} кг, осталось {num(r['remaining_mass'])} кг")
                    if "time" in codes:
                        why.append(f"время: нужно {num(p['time'])} мин, осталось {num(r['remaining_time'])} мин")
                    if not why:
                        why.append("помещается, но план с ней хуже по правилам (срочные → масса → время)")
                parts.append(f"{tid}: " + "; ".join(why))
            text[d["point_id"]] = parts
        empty_reason = None
        if not any(r["planned"] for r in plan["trucks"]) and plan["deferred"]:
            free = [pts[d["point_id"]] for d in plan["deferred"] if d["point_id"] in pts]
            lines = []
            for tid, r in rows.items():
                t = trucks.get(tid, {})
                if not t.get("available", True):
                    lines.append(f"{tid}: машина недоступна")
                elif blocked(r):
                    lines.append(f"{tid}: уже загружено больше нового лимита (превышение {num(r['excess_mass'])} кг / "
                                 f"{num(r['excess_time'])} мин) — новые заезды запрещены")
                else:
                    shortest = min(free, key=lambda p: p["time"])
                    lightest = min(free, key=lambda p: p["mass"])
                    why = []
                    if float(shortest["time"]) > float(r["remaining_time"]):
                        why.append(f"самый короткий заезд {shortest['id']} — {num(shortest['time'])} мин, "
                                   f"а остаток времени {num(r['remaining_time'])} мин")
                    if float(lightest["mass"]) > float(r["remaining_mass"]):
                        why.append(f"самая лёгкая партия {lightest['id']} — {num(lightest['mass'])} кг, "
                                   f"а остаток массы {num(r['remaining_mass'])} кг")
                    lines.append(f"{tid}: " + ("; ".join(why) or "ни одна точка не проходит одновременно по массе и времени"))
            empty_reason = "Нет доступных заездов. " + " | ".join(lines)
        return text, empty_reason

    def view_plan(saved):
        shift, plan = saved["shift"], saved["plan"]
        rejection_text, empty_reason = explain_plan(shift, plan)
        selected = {v["point_id"] for v in shift["completed"]}
        selected.update(p for row in plan["trucks"] for p in row["planned"])
        fills = {p["id"]:p["fill"] for p in shift["points"]}
        fills.update({v["point_id"]:v["fill"] for v in shift["completed"]})
        return dict(assignments={r["truck_id"]:r["planned"] for r in plan["trucks"]},
                    completed=shift["completed"], urgent_served=sorted(p for p in selected if fills[p]>=85),
                    total_mass_kg=plan["mass"], vehicle_minutes={r["truck_id"]:r["time"] for r in plan["trucks"]},
                    vehicle_loads={r["truck_id"]:r for r in plan["trucks"]},
                    deferred=[p["point_id"] for p in plan["deferred"]],
                    rejection_reasons={p["point_id"]:[f"{t}: {', '.join(reasons) or 'ограничения текущего назначения'} (добавление к текущему плану)"
                        for t, reasons in p["reasons"].items()] for p in plan["deferred"]},
                    rejection_text=rejection_text, empty_reason=empty_reason,
                    limits={t["id"]: dict(mass_kg=t["mass_limit"], time_min=t["time_limit"], available=t.get("available", True))
                            for t in shift["trucks"]},
                    objective=dict(urgent_count=plan["urgent"], total_mass_kg=plan["mass"], total_minutes=plan["time"]),
                    version=shift["version"],model=plan.get("model","unknown"),calc_ms=plan.get("calc_ms"),
                    optimal_guaranteed=plan.get("optimal_guaranteed"),model_reason=plan.get("model_reason",""),
                    solver=saved.get("ui",{}).get("solver","auto"),
                    demo={k:v for k,v in saved.get("ui",{}).items() if k not in {"events","state","solver"}},
                    core=plan.get("core"))

    def update_vehicle(vehicle_id, value):
        if vehicle_id != value.id:
            raise HTTPException(422, "id: path must match body")
        saved=load(); shift=editable(saved)
        if vehicle_id not in {t.id for t in shift.trucks}:
            raise HTTPException(404, "vehicle_id: unknown vehicle")
        shift.trucks=[Truck(id=t.id, mass_limit=value.max_mass_kg, time_limit=value.max_minutes, available=value.available)
                      if t.id==vehicle_id else t for t in shift.trucks]
        return commit(shift, "limits_changed", value.model_dump(), saved=saved)

    @app.get("/api/snapshot")
    def snapshot():
        return load()

    @app.post("/api/shift/reset")
    def reset(req: ResetRequest):
        saved=load()
        if saved["shift"]["version"]!=req.version:raise Conflict("version: stale state")
        shift=initial(req.mode);shift.version=req.version
        for i,t in enumerate(shift.trucks,1):t.id=f"V{i}"
        return view_plan(commit(shift,"shift_reset",dict(previous_shift=saved["shift"]),saved=saved,allow_closed=True))

    @app.post("/api/recovery/apply")
    def apply_recovery(req: ApplyRecovery):
        from .recovery import recovery
        saved=load();shift=editable(saved)
        if shift.version!=req.version:raise Conflict("version: stale recovery")
        options=app.state.compute(lambda: recovery(shift,saved["plan"]))
        choice=next((r for r in options["recommendations"].get(req.dimension,[]) if r["truck_id"]==req.truck_id),None)
        if choice is None:raise HTTPException(422,"recommendation: no such single-limit recovery")
        for t in shift.trucks:
            if t.id==req.truck_id:setattr(t,req.dimension,choice["new_limit"])
        return view_plan(commit(shift,"recovery_applied",req.model_dump(),saved=saved))

    @app.post("/api/recovery")
    def preview_recovery(req: dict):
        from .recovery import recovery
        saved=load();shift=editable(saved)
        if req.get("version")!=shift.version:raise Conflict("version: stale recovery")
        if sum(p.id not in {v.point_id for v in shift.completed} for p in shift.points)>8:
            raise HTTPException(422,"Interactive restore: at most 8 uncompleted points")
        return app.state.compute(lambda: recovery(shift,saved["plan"]))

    @app.post("/api/core/{operation}")
    def core_operation(operation: str, body: dict):
        from .core_bridge import core, core_shift
        saved=load()
        module=core(); raw=body.get("shift",core_shift(editable(saved)))
        validation=module.validate(raw)
        if not validation.get("ok"):return JSONResponse(validation,status_code=422)
        if operation=="validate":result=module.validate(raw)
        elif operation in {"plan","compare_modes","restore","risk"}:
            if len(raw.get("points",[]))>200:raise HTTPException(422,"points: at most 200")
            if operation in {"restore","compare_modes"} and len(raw.get("points",[]))>8:
                raise HTTPException(422,"Interactive exact restore/compare: at most 8 points; planning supports up to 200")
            kwargs={}
            if operation in {"plan","restore"}:kwargs["previous_plan"]=body.get("previous_plan")
            if operation=="restore":kwargs["point_id"]=body.get("point_id")
            if operation=="risk":kwargs["plan_"]=body.get("plan",saved["plan"].get("core") if "shift" not in body else None)
            result=app.state.compute(lambda:getattr(module,operation)(raw,**kwargs))
        else:raise HTTPException(404,"Unknown core operation")
        result["source_version"]=saved["shift"]["version"]
        return JSONResponse(result,status_code=200 if result.get("ok") else 422)

    @app.post("/api/demo/load/{case}")
    def load_demo(case: str):
        from .demos import scenario
        try:shift,metadata=scenario(case)
        except ValueError as exc:raise HTTPException(404,str(exc)) from exc
        token=workspace.set("demo")
        try:
            saved=demo_store.read();shift.version=saved["shift"]["version"] if saved else 0
            return view_plan(commit(shift,"demo_loaded",dict(scenario=case),saved=saved,allow_closed=True,metadata=metadata))
        finally:workspace.reset(token)

    @app.get("/api/control-runs")
    def control_runs():
        from .control_runs import run_controls
        from .planning import make_plan
        from .core_bridge import core, core_shift
        def by_order(shift):
            res = core().compare_modes(core_shift(shift))
            return list(res["modes"]["A"]["vehicles"][0]["selected"])
        return app.state.compute(lambda: run_controls(make_plan, explain_plan, by_order))

    @app.post("/api/demo/random")
    def load_random_demo(req: dict):
        from .control_runs import random_shift
        try:
            shift, metadata = random_shift(req.get("points", 8), req.get("vehicles", 2), req.get("seed"), req.get("tight", 0.5))
        except (TypeError, ValueError) as exc:
            raise HTTPException(422, f"параметры генератора: {exc}") from exc
        token = workspace.set("demo")
        try:
            saved = demo_store.read(); shift.version = saved["shift"]["version"] if saved else 0
            return view_plan(commit(shift, "demo_loaded", dict(scenario="random", seed=metadata["seed"]), saved=saved,
                                    allow_closed=True, metadata=metadata))
        finally:
            workspace.reset(token)

    @app.put("/api/demo/input")
    def edit_demo(shift: Shift):
        if workspace.get()!="demo":raise Conflict("Переключитесь в демонстрационную смену")
        saved=load();old=editable(saved)
        if shift.completed!=old.completed:raise Conflict("completed: выполненная история неизменна")
        before={p.id:p for p in old.points};after={p.id:p for p in shift.points}
        for visit in old.completed:
            if after.get(visit.point_id)!=before[visit.point_id]:raise Conflict(f"{visit.point_id}: выполненная точка неизменна")
        return view_plan(commit(shift,"demo_input_updated",{},saved=saved))

    @app.get("/api/points")
    def points():
        saved=load();visual=store().read_visual()
        values=[PointIn(id=p["id"],name=p["name"],material=p["material"],fill_percent=p["fill"],
                       mass_kg=p["mass"],trip_minutes=p["time"],urgent=p["fill"]>=85,
                       **visual.get("points",{}).get(p["id"],{})) for p in saved["shift"]["points"]]
        return [dict(**p.model_dump(exclude={"position"}),position=dict(x=p.x,y=p.y,z=p.z))
                for p in ensure_generated_positions(values,"container",visual.get("seed",2031))]

    @app.put("/api/points")
    def put_points(values: list[PointIn]):
        saved=load();shift=editable(saved); old={p.id:p for p in shift.points}
        shift.points=[Point(id=p.id,name=p.name,material=p.material,fill=p.fill_percent,mass=p.mass_kg,time=p.trip_minutes) for p in values]
        shift=Shift.model_validate(shift.model_dump())
        new={p.id:p for p in shift.points}
        for v in shift.completed:
            if new.get(v.point_id) != old[v.point_id]:
                raise Conflict(f"{v.point_id}: выполненная точка и её снимок неизменны")
        commit(shift,"points_updated",dict(count=len(values)),saved=saved)
        with visual_lock:
            visual=store().read_visual();visual["points"]={p.id:p.model_dump(include={"x","y","z","rotation","type","metadata"}) for p in values};store().write_visual(visual)
        return points()

    @app.get("/api/vehicles")
    def vehicles():
        visual=store().read_visual()
        values=[VehicleIn(id=t["id"],max_mass_kg=t["mass_limit"],max_minutes=t["time_limit"],available=t.get("available",True),
                         **visual.get("vehicles",{}).get(t["id"],{})) for t in load()["shift"]["trucks"]]
        return [dict(**v.model_dump(exclude={"position"}),position=dict(x=v.x,y=v.y,z=v.z))
                for v in ensure_generated_positions(values,"truck",visual.get("seed",2031))]

    @app.put("/api/vehicles/{vehicle_id}")
    def put_vehicle(vehicle_id: str, value: VehicleIn):
        update_vehicle(vehicle_id,value)
        with visual_lock:
            visual=store().read_visual();visual.setdefault("vehicles",{})[value.id]=value.model_dump(include={"x","y","z","rotation","type","metadata"});store().write_visual(visual)
        return value

    @app.get("/api/world")
    def world():
        v=store().read_visual();seed=v.get("seed",2031)
        return dict(seed=seed,bounds_radius=v.get("layout",{}).get("bounds_radius",230),site=site_descriptor(seed),layout=v.get("layout"))

    @app.put("/api/world")
    def put_world(layout: CityLayoutIn):
        with visual_lock:
            v=store().read_visual();v.update(seed=layout.seed,layout=layout.model_dump(),route_statuses={});store().write_visual(v)
        return world()

    @app.get("/api/routes")
    def get_routes():
        saved=load();visual=store().read_visual()
        assignments={r["truck_id"]:r["planned"] for r in saved["plan"]["trucks"]}
        return build_routes(assignments,[VehicleIn.model_validate(v) for v in vehicles()],
                            [PointIn.model_validate(p) for p in points()],visual.get("layout"),visual.get("route_statuses",{}))

    @app.post("/api/routes/start")
    def start_routes():
        routes=get_routes()
        if not routes:raise Conflict("Нет маршрутов: сохраните учебную планировку и рассчитайте назначения")
        with visual_lock:
            v=store().read_visual();statuses=v.setdefault("route_statuses",{})
            for r in routes:
                if r["status"] in {"planned","paused","waiting"}:statuses[r["id"]]="running"
            store().write_visual(v)
        return get_routes()

    @app.put("/api/routes/{route_id}/status")
    def route_status(route_id: str, value: RouteStatusIn):
        if route_id not in {r["id"] for r in get_routes()}:raise HTTPException(404,"route_id: unknown route")
        with visual_lock:
            v=store().read_visual();v.setdefault("route_statuses",{})[route_id]=value.status;store().write_visual(v)
        return next(r for r in get_routes() if r["id"]==route_id)

    @app.put("/api/vehicles")
    def put_vehicles(values: list[VehicleIn]):
        saved=load();shift=editable(saved)
        shift.trucks=[Truck(id=t.id,mass_limit=t.max_mass_kg,time_limit=t.max_minutes,available=t.available) for t in values]
        commit(shift,"fleet_updated",dict(count=len(values)),saved=saved)
        return vehicles()

    @app.get("/api/plan")
    def get_plan():
        return view_plan(load())

    @app.put("/api/solver")
    def put_solver(body: dict):
        value = str((body or {}).get("solver", ""))
        if value not in ("auto", "exact", "nn", "heuristic"):
            raise HTTPException(422, "solver: допустимо auto, exact, nn, heuristic")
        saved=load()
        return view_plan(commit(editable(saved),"solver_changed",dict(solver=value),saved=saved,metadata=dict(solver=value)))

    @app.post("/api/optimize")
    def optimize():
        saved=load()
        return view_plan(commit(editable(saved),"plan_created",{},saved=saved))

    @app.post("/api/trips/complete")
    def complete(req: TripIn):
        saved=load();shift=editable(saved)
        if any(v.point_id==req.point_id for v in shift.completed):
            raise Conflict("point_id: рейс уже выполнен")
        if not any(r["truck_id"]==req.vehicle_id and req.point_id in r["planned"] for r in saved["plan"]["trucks"]):
            raise Conflict("point_id/vehicle_id: рейс отсутствует в сохранённом плане этой машины")
        p=next(p for p in shift.points if p.id==req.point_id)
        shift.completed.append(CompletedVisit(point_id=p.id,truck_id=req.vehicle_id,
            mass=req.actual_mass_kg if req.actual_mass_kg is not None else p.mass,
            time=req.actual_minutes if req.actual_minutes is not None else p.time,fill=p.fill,
            sequence=max((v.sequence for v in shift.completed),default=0)+1))
        return view_plan(commit(shift,"trip_completed",req.model_dump(),saved=saved))

    @app.post("/api/simulation/traffic")
    def traffic(req: TrafficIn):
        saved=load();shift=editable(saved)
        if len(req.point_ids)!=len(set(req.point_ids)) or not req.point_ids:
            raise HTTPException(422,"point_ids: нужен непустой список без дублей")
        if set(req.point_ids)-{p.id for p in shift.points}:
            raise HTTPException(404,"point_ids: неизвестная точка")
        if set(req.point_ids)&{v.point_id for v in shift.completed}:
            raise Conflict("point_ids: нельзя менять время выполненного заезда")
        for p in shift.points:
            if p.id in req.point_ids:p.time+=req.delay_minutes
        return view_plan(commit(shift,"traffic_delay",req.model_dump(),saved=saved))

    @app.post("/api/limits")
    def limits(req: LimitsIn):
        v=next((v for v in vehicles() if v["id"]==req.vehicle_id),None)
        if v is None:raise HTTPException(404,"vehicle_id: unknown vehicle")
        v.update(max_mass_kg=req.max_mass_kg,max_minutes=req.max_minutes)
        return view_plan(update_vehicle(req.vehicle_id,VehicleIn(**v)))

    @app.post("/api/breakdown")
    def breakdown(req: BreakdownIn):
        v=next((v for v in vehicles() if v["id"]==req.vehicle_id),None)
        if v is None:raise HTTPException(404,"vehicle_id: unknown vehicle")
        v["max_minutes"]=req.new_max_minutes
        return view_plan(update_vehicle(req.vehicle_id,VehicleIn(**v)))

    @app.get("/api/shift")
    def shift_view():
        saved=load()
        return dict(state=saved.get("ui",{}).get("state","IN_PROGRESS" if saved["shift"]["completed"] else "PLANNED"),
                    version=saved["shift"]["version"],completed=[dict(point_id=v["point_id"],vehicle_id=v["truck_id"],
                    actual_mass_kg=v["mass"],actual_minutes=v["time"]) for v in saved["shift"]["completed"]])

    @app.post("/api/shift/complete")
    def finish_shift():
        saved=load();commit(editable(saved),"shift_completed",{},saved=saved,state="COMPLETED")
        return shift_view()

    @app.get("/api/history")
    def history():
        return list(reversed(load().get("ui",{}).get("events",[])))

    @app.get("/api/analytics")
    def analytics():
        # The original QA experiment is real, separate from operational state.
        from .api import ROOT
        import json
        rows=json.loads((ROOT/"docs/backend/experiment/results.json").read_text(encoding="utf-8"))
        summary=json.loads((ROOT/"docs/backend/experiment/summary.json").read_text(encoding="utf-8"))
        scenarios=[]
        for row in rows:
            group,step=row["scenario"].split("/",1)
            key=(group,step)
            item=next((x for x in scenarios if (x["shift"],x["scenario"])==key),None)
            if item is None:
                u,m,t=row["expected"]
                item=dict(shift=key[0],scenario=key[1],oracle=dict(urgent=u,mass_kg=m,minutes=t),algorithms={});scenarios.append(item)
            item["algorithms"][row["mode"]]=row["actual"]
        return dict(scenarios=scenarios,summary={k:dict(optimal_scenarios=v["optimal"],limit_violations=v["violations"],errors=v["errors"]) for k,v in summary.items()})

    @app.get("/api/runtime")
    def runtime_memory():
        """Read-only Linux memory counters for checking the free hosting limit."""
        def counter(*paths):
            for path in paths:
                try:
                    return int(Path(path).read_text().strip())
                except (OSError, ValueError):
                    continue
            return None
        process = {}
        try:
            for line in Path("/proc/self/status").read_text().splitlines():
                key, _, value = line.partition(":")
                if key in {"VmRSS", "VmHWM"}:
                    process[key] = int(value.split()[0]) * 1024
        except (OSError, ValueError, IndexError):
            pass
        return dict(process_rss_bytes=process.get("VmRSS"), process_peak_rss_bytes=process.get("VmHWM"),
            container_current_bytes=counter("/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory/memory.usage_in_bytes"),
            container_peak_bytes=counter("/sys/fs/cgroup/memory.peak", "/sys/fs/cgroup/memory/memory.max_usage_in_bytes"),
            container_limit_bytes=counter("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"))

    serve_frontend(app)
    load()  # Initialize once before COIN's parallel first-load requests arrive.
    return app


def serve_frontend(app):
    """Публичный запуск одним портом: собранный интерфейс (frontend/dist) раздаётся тем же сервером, что и /api.

    Локально в режиме разработки интерфейс отдаёт Vite, и этот код ничего не меняет: маршруты /api объявлены раньше.
    """
    import os
    from fastapi.staticfiles import StaticFiles
    from starlette.exceptions import HTTPException as StarletteHTTPException
    dist = Path(os.environ.get("GREENPULSE_FRONTEND_DIST", Path(__file__).resolve().parents[1] / "frontend" / "dist"))
    if not (dist / "index.html").is_file():
        return

    class SinglePage(StaticFiles):
        async def get_response(self, path, scope):
            try:
                return await super().get_response(path, scope)
            except StarletteHTTPException as exc:
                if exc.status_code != 404 or path.startswith("api"):
                    raise
                return await super().get_response("index.html", scope)

    app.mount("/", SinglePage(directory=dist, html=True), name="frontend")
