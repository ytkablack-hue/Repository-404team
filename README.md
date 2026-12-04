# GREENPULSE

Local intelligent dispatch system for two recycling collection vehicles. The optimizer assigns each whole collection point to one vehicle or defers it, subject to independent payload and trip-time limits. Each trip time already includes return to the depot; unloading occurs once at shift end.

## Requirements

- Python 3.11+
- Node.js 20 or newer

## Run locally (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn greenpulse.api:app --reload
```

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. API documentation is at http://localhost:8000/docs. SQLite data is stored at `backend/greenpulse.sqlite3`; override with `GREENPULSE_DB` to use a different database. The API seeds the provided A–D control case on first startup only.

For a one-step restart, run `Restart-Greenpulse.ps1` from the project folder (or execute `powershell -ExecutionPolicy Bypass -File .\Restart-Greenpulse.ps1`). It restarts the project API/frontend on ports 8000/5173, waits for both health checks, then opens the site. Logs are written to `.greenpulse-logs` in the project folder. Use `-NoBrowser` to restart and check the services without opening a browser.

## Tests and benchmark

```powershell
cd backend
python -m pytest -q
python export_experiments.py
```

Benchmark output is written to `experiments/benchmark.json`, including all 12 scenarios, algorithm assignments, an independent exhaustive oracle, per-scenario limit violations/repeated assignments/objective differences, and aggregate scores for algorithms A, B, and C.

## Demo walkthrough

1. Dashboard → **Optimize fleet plan**. The reference plan serves A on V1 and B+C on V2 (3 urgent stops, 75 kg).
2. Dispatch → inspect assignment limits and any deferral explanations.
3. Simulation → complete A on V1, reduce V2 to 25 minutes, then replan. Completed A remains fixed while V2 can collect C+D; shift totals include the completed 30 kg.
4. Simulation → use **What if?** beside a deferred point to see a capacity/time delta and alternate assignment.
5. Analytics → compare sequential, split optimization, and exact joint search against the enumerated reference across 12 cases. Download the raw data from `GET /api/analytics` or regenerate the JSON file.
6. History → review plan, trip, and limit events.

For an isolated 3D motion demonstration, open `http://localhost:5173/?demo=routes`. It starts three trucks on the sample road network, brakes at eight service stops per route, resumes after each timed service, and returns to the depot. This query mode uses `createDemoEnterprise()` and never writes sample objects to the dispatch API.

## Frontend experience — fullscreen 3D digital twin

- The application keeps one full-screen 3D canvas mounted behind compact system overlays and independent floating windows. Overview, Routes, Containers, Transport, Events, and Tools can be open together. Windows support drag, resize, focus ordering, close, minimize, and restore from the dock. Window state is separate from the engine, so opening or closing a window does not reset the scene or camera.
- The former 2D SVG map and separate Fleet 3D preview are removed. The live scene uses the supplied industrial-yard model and spatial objects from the backend. `/api/routes` returns road-network geometry, ordered service stops, and route status; the client renders and animates those paths without doing logistics optimization.
- A deterministic, seeded city layout stores its exact roads, intersections, parks, buildings, trees, and street lights in the backend. The dice control changes the backend-owned layout; deterministic backend-generated coordinates are tagged as generated and kept distinct from manually supplied coordinates.
- Routes displays the backend path, stop order, status, and run/pause controls. Truck GLBs use their named wheel and steering pivots; wheel spin follows actual velocity and steering follows path curvature. Container and Transport windows expose supported fields and identify unavailable telemetry.

## GREEN TECH 3D engine

The design-independent React Three Fiber library lives at `frontend/packages/greentech-3d-engine`. It provides typed scene data, reusable industrial objects, camera and selection controls, route animation, simulation events, replaceable GLTF assets with procedural fallbacks, and an adapter for the current API. Its isolated `?demo=routes` scenario demonstrates motion without sending sample data to the dispatch backend.

GreenTech Asset Pack 1.1.0 is installed under `frontend/public/3d-assets/`. Its industrial-yard GLB is the static scene environment; refined truck and container GLBs are registered for live objects when the backend supplies spatial positions. PBR texture maps are included with the pack.

From `frontend/`, run `npm run build:engine` to compile it and `npm run test:engine` to run its contract tests. The full `npm run build` compiles both the library and the app. See the package README for integration examples, model registration, scene contracts, and backend limitations.

## Backend model limits

The API stores spatial coordinates for containers and vehicles, a canonical seeded road layout, and route geometry with ordered stops and status. Routes follow the saved road centerlines; short connectors join off-road vehicle/container anchors to the nearest road segment. The dispatch optimizer still uses the configured trip-minute values and does not calculate trip time from route distance, fuel, or work windows.

## API

`/api/world`, `/api/points`, `/api/vehicles`, `/api/routes`, `/api/routes/start`, `/api/routes/{route_id}/status`, `/api/optimize`, `/api/trips/complete`, `/api/limits`, `/api/breakdown`, `/api/counterfactual/{point_id}`, `/api/analytics`, `/api/history`, `/api/shift`, and `/api/health`. FastAPI/Pydantic validate inputs. Completed trips are stored separately and are idempotent by point ID.

## Protection walkthrough

Show the exact control case, explain the lexicographic objective, then demonstrate that trip times include each return and that a completed visit is fixed through a breakdown replan. Explain that the exact optimizer is exponential (`O(3^n)`) and intended for small shifts; larger instances need a separately specified scalable solver.
