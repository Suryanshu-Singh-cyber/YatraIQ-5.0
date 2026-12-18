"""Create distributable YatraIQ_5.0.zip excluding dependencies, caches, secrets, and builds."""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "YatraIQ_5.0.zip"

EXCLUDE_DIRS = {
    "node_modules",
    ".next",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    ".aws-sam",
    ".git",
    "dist",
    "build",
    "out",
}
EXCLUDE_EXTS = {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".log", ".pem", ".key"}
EXCLUDE_FILES = {".env", ".env.local", "YatraIQ_5.0.zip"}


def main() -> None:
    count = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in ROOT.rglob("*"):
            if path.is_dir():
                continue
            rel = path.relative_to(ROOT)
            if any(part in EXCLUDE_DIRS for part in rel.parts):
                continue
            if path.name in EXCLUDE_FILES or path.suffix.lower() in EXCLUDE_EXTS:
                continue
            zf.write(path, arcname=str(Path("YatraIQ_5.0") / rel))
            count += 1
    size_kb = OUT.stat().st_size / 1024
    print(f"Created {OUT} ({count} files, {size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
