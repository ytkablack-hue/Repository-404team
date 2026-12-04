"""Export actual API responses using the real kernel and a disposable SQLite."""
import argparse
import copy
import json
from pathlib import Path
import tempfile

from fastapi.testclient import TestClient

from .api import ROOT, create_app, initial
from .planning import team_solver


def generate():
    files, entries = {}, []
    with tempfile.TemporaryDirectory() as directory, TestClient(create_app(Path(directory)/"examples.sqlite3")) as client:
        def record(name, method, path, body=None, status=200):
            response = client.request(method, path, **({"json": body} if body is not None else {}))
            if response.status_code != status:
                raise RuntimeError(f"{name}: {response.status_code}: {response.text}")
            if body is not None:
                files[f"{name}.request.json"] = body
            files[f"{name}.response.json"] = response.json()
            entries.append(dict(name=name, method=method, path=path, status=status))
            return response.json()

        health = record("00-health", "GET", "/api/health")
        if not health["optimizer_ready"]:
            raise RuntimeError("Examples require the real team kernel; no fixture is used")
        saved = record("01-reset-single", "POST", "/api/shift/reset", {"version":0,"mode":"single"})
        record("02-get-shift", "GET", "/api/shift")
        record("03-plan-fleet", "POST", "/api/plan", initial("fleet").model_dump())
        assert client.get("/api/shift").json() == saved
        saved = record("04-complete-A", "POST", "/api/shift/complete",
                       {"version":saved["shift"]["version"],"point_id":"A","truck_id":"M1","actual_mass":30,"actual_time":15})
        stale = copy.deepcopy(saved["shift"])
        body = copy.deepcopy(saved["shift"])
        body["trucks"][0]["time_limit"] = 30
        saved = record("05-replan-time-30", "PUT", "/api/shift", body)
        body = copy.deepcopy(saved["shift"])
        body["trucks"][0]["mass_limit"] = 25
        saved = record("06-mass-below-actual", "PUT", "/api/shift", body)
        body = copy.deepcopy(saved["shift"])
        body["points"][0]["fill"] = 101
        record("07-invalid-fill", "PUT", "/api/shift", body, 422)
        record("08-already-completed", "POST", "/api/shift/complete",
               {"version":saved["shift"]["version"],"point_id":"A","truck_id":"M1"}, 409)
        record("09-stale-version", "PUT", "/api/shift", stale, 409)
        assert client.get("/api/shift").json() == saved
        saved = record("10-reset-fleet", "POST", "/api/shift/reset",
                       {"version":saved["shift"]["version"],"mode":"fleet"})
        saved = record("11-complete-fleet-A", "POST", "/api/shift/complete",
                       {"version":saved["shift"]["version"],"point_id":"A","truck_id":"M1"})
        body = copy.deepcopy(saved["shift"])
        body["trucks"][1]["time_limit"] = 25
        saved = record("12-fleet-breakdown", "PUT", "/api/shift", body)
        forecast = record("13-recovery-preview", "POST", "/api/recovery", {"version":saved["shift"]["version"]})
        assert client.get("/api/shift").json() == saved
        option = forecast["recommendations"]["time_limit"][0]
        body = copy.deepcopy(saved["shift"])
        body["trucks"][1]["time_limit"] = option["new_limit"]
        record("14-recovery-apply", "PUT", "/api/shift", body)
    files["optimizer.request.json"] = initial("fleet").model_dump()
    files["optimizer.response.json"] = team_solver(initial("fleet"))
    files["index.json"] = dict(source="actual FastAPI TestClient + real greenpulse kernel + temporary SQLite",
                               contract="shift-v1", examples=entries)
    return files


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    destination = ROOT/"docs/backend/api-examples"
    files = generate()
    if args.check:
        for name, content in files.items():
            def semantic(value):
                if isinstance(value,dict):return {k:semantic(v) for k,v in value.items() if k!='calc_ms'}
                if isinstance(value,list):return [semantic(v) for v in value]
                return value
            if semantic(json.loads((destination/name).read_text(encoding="utf-8"))) != semantic(content):
                raise RuntimeError(f"API example is outdated: {name}")
        print(f"{len(files)} API example files match real responses (excluding variable calc_ms)")
    else:
        destination.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (destination/name).write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Exported {len(files)} actual API example files")


if __name__ == "__main__":
    main()
