"""Evaluate the frozen gallery sample through the same HTTP API as the UI."""
import hashlib
import json
import sys
import time
from pathlib import Path

import httpx

root = Path("/dataset")
measurements = root / "measurements"
measurements.mkdir(exist_ok=True)
stage = sys.argv[1]
assert stage in ("before", "after", "fixed", "repeat", "challenge", "reverse", "v3", "back")
with httpx.Client(base_url="http://ml:8080", timeout=29, trust_env=False) as client:
    order = range(100, 0, -1) if stage == "repeat" else range(1, 101)
    if stage == "challenge":
        order = range(101, 151)
    elif stage == "reverse":
        order = range(150, 100, -1)
    if stage in ("v3", "back"):
        order = range(1, 151) if stage == "v3" else range(150, 0, -1)
    for i in order:
        dest = measurements / f"{stage}{i:03}.json"
        if dest.exists() and stage not in ("repeat", "reverse", "v3", "back"):
            continue
        photo = root / "photos" / f"{i:03}.jpg"
        data = photo.read_bytes()
        started = time.monotonic()
        response = client.post("/analysis", content=data)
        response.raise_for_status()
        result = response.json()
        result["ms"] = round((time.monotonic()-started)*1000)
        result["sha256"] = hashlib.sha256(data).hexdigest()
        assert "quality_score" in result
        dest.write_text(json.dumps(result, ensure_ascii=False))
        print(i, flush=True)
