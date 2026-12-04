import json
from pathlib import Path
from greenpulse.experiments import scenarios

result = scenarios()
target = Path(__file__).resolve().parents[1] / "experiments" / "benchmark.json"
target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(result, indent=2), encoding="utf-8")
print(f"Wrote {len(result['scenarios'])} scenarios to {target}")
