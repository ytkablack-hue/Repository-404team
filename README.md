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

## Frontend experience — fullscreen 3D digital twin

- The application keeps one full-screen 3D canvas mounted behind compact system overlays and independent floating windows. Overview, Routes, Containers, Transport, Events, and Tools can be open together. Windows support drag, resize, focus ordering, close, minimize, and restore from the dock. Window state is separate from the engine, so opening or closing a window does not reset the scene or camera.
- The former 2D SVG map and separate Fleet 3D preview are removed. The live scene uses the supplied static industrial-yard model from Asset Pack 1.1.0. Dynamic containers and vehicles still require explicit API coordinates; the current API provides none, and route geometry/order is also unavailable, so those objects and routes are not placed at guessed positions. Lists, optimizer assignments, event history, analytics, and simulations remain connected to the existing backend.
- A deterministic, seeded city backdrop generates a connected grid of roads, intersections, parks, buildings, trees, and street lights using instanced geometry. The seed is saved in the browser; the dice control generates a new city without writing data to the backend. The generated town is environmental scenery and is not used to invent optimizer routes.
- Routes shows actual optimizer assignments grouped by vehicle and labels stops as unordered. Container and Transport windows expose supported fields and identify unavailable telemetry. Tools contains operations, analytics, and history.

## GREEN TECH 3D engine

The design-independent React Three Fiber library lives at `frontend/packages/greentech-3d-engine`. It provides typed scene data, reusable industrial objects, camera and selection controls, route animation, simulation events, replaceable GLTF assets with procedural fallbacks, and an adapter for the current API. It does not provide dashboard styling or fabricate coordinates/routes absent from the backend.

GreenTech Asset Pack 1.1.0 is installed under `frontend/public/3d-assets/`. Its industrial-yard GLB is the static scene environment; refined truck and container GLBs are registered for live objects when the backend supplies spatial positions. PBR texture maps are included with the pack.

From `frontend/`, run `npm run build:engine` to compile it and `npm run test:engine` to run its contract tests. The full `npm run build` compiles both the library and the app. See the package README for integration examples, model registration, scene contracts, and backend limitations.

## Backend model limits

There are no coordinates, road segments, service-capacity field, vehicle type, work windows, unloading point model, or per-run algorithm timing fields in the current API. Those would require product/data-model decisions before a true geographic map, road-level traffic, distance, fuel, or time-window optimizer can be represented. GREENPULSE currently optimizes independent round trips by mass, time, and urgency.

## API

`/api/points`, `/api/vehicles`, `/api/optimize`, `/api/trips/complete`, `/api/limits`, `/api/breakdown`, `/api/counterfactual/{point_id}`, `/api/analytics`, `/api/history`, `/api/shift`, and `/api/health`. FastAPI/Pydantic validate inputs. Completed trips are stored separately and are idempotent by point ID.

## Protection walkthrough

Show the exact control case, explain the lexicographic objective, then demonstrate that trip times include each return and that a completed visit is fixed through a breakdown replan. Explain that the exact optimizer is exponential (`O(3^n)`) and intended for small shifts; larger instances need a separately specified scalable solver.
