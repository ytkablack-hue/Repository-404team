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

## API

`/api/points`, `/api/vehicles`, `/api/optimize`, `/api/trips/complete`, `/api/limits`, `/api/breakdown`, `/api/counterfactual/{point_id}`, `/api/analytics`, `/api/history`, `/api/shift`, and `/api/health`. FastAPI/Pydantic validate inputs. Completed trips are stored separately and are idempotent by point ID.

## Protection walkthrough

Show the exact control case, explain the lexicographic objective, then demonstrate that trip times include each return and that a completed visit is fixed through a breakdown replan. Explain that the exact optimizer is exponential (`O(3^n)`) and intended for small shifts; larger instances need a separately specified scalable solver.
