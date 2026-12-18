"""Live Uvicorn startup + HTTP endpoint smoke check."""
from __future__ import annotations

import os
import subprocess
import sys
import time
import httpx

HOST = os.getenv("API_HOST", "127.0.0.1")
PORT = int(os.getenv("SMOKE_PORT", "5050"))
BASE_URL = f"http://{HOST}:{PORT}"


def main() -> int:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", HOST, "--port", str(PORT)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        ready = False
        for _ in range(30):
            try:
                r = httpx.get(f"{BASE_URL}/api/health", timeout=1.0)
                if r.status_code == 200:
                    ready = True
                    print("HEALTH:", r.status_code, r.json())
                    break
            except Exception:
                time.sleep(0.5)
        if not ready:
            print("Server did not become ready in time.")
            print(proc.stderr.read().decode("utf-8", errors="ignore")[:1000])
            return 1

        sys_r = httpx.get(f"{BASE_URL}/api/system/status", timeout=15.0)
        j_r = httpx.get(f"{BASE_URL}/api/journeys", timeout=5.0)
        d_r = httpx.get(f"{BASE_URL}/api/journeys/demo-in-winter-rail?include_weather=false", timeout=5.0)
        print("SYSTEM:", sys_r.status_code, "tests=", sys_r.json().get("tests", {}).get("passed"), "ai=", sys_r.json().get("ai", {}).get("mode"), "ocr=", sys_r.json().get("ocr", {}).get("mode"))
        print("JOURNEYS:", j_r.status_code, len(j_r.json().get("journeys", [])))
        print("DEMO_A:", d_r.status_code, d_r.json()["assessment"]["connection"]["status"], "decay_pts=", len(d_r.json()["assessment"]["option_decay"]["points"]))
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
