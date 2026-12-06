# Copyright (c) 2026 Joshua Almeida
"""File-based kill switch (docs/IDEA.md section 6.2).

Presence of the configured file means autonomy is engaged-off.
A robot adapter should also poll a hardware e-stop and treat it
as engaged.
"""

from __future__ import annotations

from pathlib import Path


class KillSwitch:
    def __init__(self, path: str | Path = "autonomy.disabled"):
        self.path = Path(path)

    def engaged(self) -> bool:
        return self.path.exists()

    def engage(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("disabled\n", encoding="utf-8")

    def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()
