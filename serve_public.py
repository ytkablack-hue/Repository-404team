"""Запуск GreenPulse одним портом для показа по ссылке (туннель или сервер).

Собирает интерфейс (frontend/dist) и запускает backend на 127.0.0.1:8080 — он же раздаёт интерфейс.
Дальше публичную ссылку даёт туннель, например:  cloudflared tunnel --url http://127.0.0.1:8080

    python serve_public.py            # Windows: .venv\\Scripts\\python serve_public.py
    python serve_public.py --port 8080
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8080)))
    parser.add_argument("--no-build", action="store_true", help="не пересобирать интерфейс")
    parser.add_argument("--database", type=Path, default=ROOT / "greenpulse-public.sqlite3",
                        help="отдельная база для публичного показа (не рабочая смена)")
    args = parser.parse_args()
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm") or "npm"
    if not args.no_build:
        if not (ROOT / "frontend" / "node_modules").is_dir():
            subprocess.run([npm, "ci"], cwd=ROOT / "frontend", check=True)
        subprocess.run([npm, "run", "build"], cwd=ROOT / "frontend", check=True)
    if not (ROOT / "frontend" / "dist" / "index.html").is_file():
        sys.exit("Нет frontend/dist/index.html: сборка интерфейса не удалась")
    database = args.database.resolve()
    database.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "ECODISPATCH_DB": str(database)}
    print(f"GreenPulse: http://127.0.0.1:{args.port}  (интерфейс и API на одном порту)\n"
          f"Отдельная база: {database}; доступ только через локальный адрес/туннель.", flush=True)
    subprocess.run([sys.executable, "-m", "uvicorn", "backend.team_api:create_team_app", "--factory",
                    "--host", "127.0.0.1", "--port", str(args.port)], cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    main()
