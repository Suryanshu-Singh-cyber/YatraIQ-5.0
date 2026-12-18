"""Run consolidated pytest suite + benchmark and write real JSON artifacts."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "--tb=short"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr)

    # Parse passed / failed counts from pytest summary
    passed = 0
    failed = 0
    for line in proc.stdout.splitlines():
        if " passed" in line or " failed" in line:
            parts = line.replace(",", "").split()
            for i, p in enumerate(parts):
                if p == "passed" and i > 0 and parts[i - 1].isdigit():
                    passed = int(parts[i - 1])
                if p == "failed" and i > 0 and parts[i - 1].isdigit():
                    failed = int(parts[i - 1])

    results = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "exit_code": proc.returncode,
        "passed": passed,
        "failed": failed,
        "total": passed + failed,
        "command": "python -m pytest -v --tb=short",
    }
    (ROOT / "test_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    from backend.domain.benchmark import run_benchmark
    run_benchmark(ROOT / "benchmark_results.json")
    print(f"Wrote test_results.json ({passed} passed, {failed} failed) and benchmark_results.json")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
