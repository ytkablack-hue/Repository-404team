"""Real Uvicorn HTTP startup/shutdown check; no optimizer fixture is injected."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx


def main():
    with tempfile.TemporaryDirectory() as directory:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        env = dict(os.environ, ECODISPATCH_DB=str(Path(directory) / "smoke.sqlite3"))
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.api:create_app",
            "--factory", "--host", "127.0.0.1", "--port", str(port)], env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=1) as client:
                for _ in range(50):
                    if process.poll() is not None:
                        raise RuntimeError("Uvicorn exited before readiness")
                    try:
                        health = client.get("/api/health")
                        break
                    except (httpx.ConnectError, httpx.ConnectTimeout):
                        time.sleep(.1)
                else:
                    raise RuntimeError("Uvicorn startup timeout")
                assert health.status_code == 200, health.text
                assert client.get("/docs").status_code == 200
                assert client.get("/openapi.json").status_code == 200
                assert client.get("/api/shift").status_code == 404
                reset = client.post("/api/shift/reset", json={"version": 0})
                ready = health.json()["optimizer_ready"]
                assert reset.status_code == (200 if ready else 503), reset.text
                if ready:
                    assert reset.json()["plan"]["mass"] == 50, reset.text
                print(f"Real HTTP: health/docs/OpenAPI 200; uninitialized shift 404; optimizer_ready={ready}; reset {reset.status_code}")
        finally:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    main()
