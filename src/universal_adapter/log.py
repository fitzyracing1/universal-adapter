# Copyright (c) 2026 Joshua Almeida
"""Append-only JSONL action log (docs/IDEA.md section 6.3)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAX_FIELD = 8000


def _clip(value: Any) -> Any:
    text = json.dumps(value, default=str) if not isinstance(value, str) else value
    if len(text) <= MAX_FIELD:
        return value
    if isinstance(value, str):
        return value[:MAX_FIELD] + "...[truncated]"
    return {"truncated": True, "preview": text[:MAX_FIELD]}


class ActionLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._seq = 0
        # Open only for append, for the life of the process. Never truncate.
        self._fp = self.path.open("a", encoding="utf-8")

    def append(
        self,
        action: str,
        inputs: Any,
        status: str,
        source: str = "loop",
        result: Any = None,
        error: str | None = None,
        duration_ms: int | None = None,
    ) -> dict[str, Any]:
        self._seq += 1
        now = datetime.now(timezone.utc)
        record = {
            "seq": self._seq,
            "time": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "epoch_ms": int(now.timestamp() * 1000),
            "source": source,
            "action": action,
            "inputs": _clip(inputs),
            "status": status,
            "result": _clip(result),
            "error": error,
            "duration_ms": duration_ms,
        }
        self._fp.write(json.dumps(record, separators=(",", ":"), default=str) + "\n")
        self._fp.flush()
        return record

    def close(self) -> None:
        self._fp.close()
