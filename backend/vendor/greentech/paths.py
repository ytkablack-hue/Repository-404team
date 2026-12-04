"""Подключает папки проекта к пути импорта, чтобы модули находили друг друга по короткому имени
(`from optimizer import ...`). Импортируется первой строкой каждого скрипта и core/api.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for _d in ("core", "experiments", "nn", "research", "tests"):
    _p = str(ROOT / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)
