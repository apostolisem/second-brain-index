"""The read-only snapshot the iPhone app reads (docs/mobile-snapshot.md).

Written into a cloud-synced folder as ``sbh.json``. Only rewritten when its
content changed, so the sync client is not uploading the same file on every
refresh; ``generatedAt`` therefore says when the content last changed.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .json_lists import write_text_atomic

FORMAT = 1
APP_NAME = "SecondBrainHub"
FILE_NAME = "sbh.json"


def app_version() -> str:
    """The version in version.txt, or "" when the build does not carry it."""
    candidates = [Path(__file__).resolve().parent.parent / "version.txt"]
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        candidates.insert(0, Path(bundle) / "version.txt")
    for path in candidates:
        try:
            return path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
    return ""


def snapshot_text(document: dict[str, Any]) -> str:
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_snapshot(
    directory: Path, body: dict[str, Any], now: datetime | None = None
) -> bool:
    """Write ``sbh.json`` into ``directory``; False when it was already current.

    ``body`` holds everything but the header keys. Raises OSError when the
    folder cannot be written.
    """
    document: dict[str, Any] = {
        **body,
        "format": FORMAT,
        "app": APP_NAME,
        "appVersion": app_version(),
    }
    path = directory / FILE_NAME
    try:
        previous = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    if isinstance(previous, dict):
        previous.pop("generatedAt", None)
        if previous == json.loads(snapshot_text(document)):
            return False
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    document["generatedAt"] = stamp.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    directory.mkdir(parents=True, exist_ok=True)
    write_text_atomic(path, snapshot_text(document))
    return True
