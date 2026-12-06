# Copyright (c) 2026 Joshua Almeida
"""Screen adapter sketch (phone or desktop).

A real Android build uses an AccessibilityService (dispatchGesture,
takeScreenshot) with MediaProjection as the fallback, as in
fitzyracing1/universal-ai. A desktop build uses the platform
screenshot API plus mouse and keyboard injection (and optional UI
Automation / macOS Accessibility / AT-SPI).

This sketch keeps the same contract and records what it would do,
so the loop and the tests can run without a display.
"""

from __future__ import annotations

import time
from typing import Callable

from .actions import SCREEN_TYPES, COMMON_TYPES, Action, ActionResult, normalised_xy
from .adapter import CapabilitySet, Image, Observation, SafetyLimits, refuse_if_killed
from .kill_switch import KillSwitch
from .log import ActionLog

FrameGrabber = Callable[[], Image | None]


class ScreenAdapter:
    def __init__(
        self,
        log: ActionLog,
        kill_switch: KillSwitch,
        grabber: FrameGrabber | None = None,
        platform: str = "screen",
        width: int = 720,
        height: int = 1280,
    ):
        self.log = log
        self.kill_switch = kill_switch
        self.grabber = grabber
        self.platform = platform
        self.screen_width = width
        self.screen_height = height
        self._limits = SafetyLimits(late_policy="noop")

    def capabilities(self) -> CapabilitySet:
        return CapabilitySet(
            platform=self.platform,
            action_types=SCREEN_TYPES | COMMON_TYPES,
            observation_channels=frozenset({"image", "text"}),
        )

    def limits(self) -> SafetyLimits:
        return self._limits

    def observe(self) -> Observation:
        image = self.grabber() if self.grabber else Image(
            name="screen", width=self.screen_width, height=self.screen_height
        )
        images = [image] if image is not None else []
        return Observation(
            step=0,
            timestamp_ms=int(time.time() * 1000),
            goal="",
            images=images,
            text=None,
            sensors={"screen_width": self.screen_width, "screen_height": self.screen_height},
            capabilities=sorted(self.capabilities().action_types),
            limits=self._limits.to_json(),
        )

    def _to_pixels(self, x: float, y: float) -> tuple[int, int]:
        return int(x * (self.screen_width - 1)), int(y * (self.screen_height - 1))

    def act(self, action: Action) -> ActionResult:
        refuse_if_killed(self)
        typ = action.type
        # In a real adapter the branches below call the platform. Here they
        # return the pixel command a platform backend would receive.
        if typ in {"tap", "hold", "move_cursor"}:
            x, y = normalised_xy(action)
            px, py = self._to_pixels(x, y)
            return ActionResult(True, {"pixel": [px, py], "normalised": [x, y]})
        if typ == "swipe":
            x1, y1 = normalised_xy(action, "x1", "y1")
            x2, y2 = normalised_xy(action, "x2", "y2")
            return ActionResult(True, {
                "from": list(self._to_pixels(x1, y1)),
                "to": list(self._to_pixels(x2, y2)),
                "duration_ms": action.get("duration_ms", 300),
            })
        if typ == "gesture":
            return ActionResult(True, {"strokes": action.get("strokes")})
        if typ in {"key", "type_text", "launch_app", "screenshot"}:
            return ActionResult(True, {"command": typ, "args": dict(action.args)})
        if typ == "wait_frames":
            frames = max(0, min(int(action.get("frames", 0)), self._limits.max_wait_frames))
            time.sleep(frames * (1.0 / 60.0))
            return ActionResult(True, {"frames": frames})
        if typ == "wait":
            ms = max(0, min(int(action.get("ms", 0)), self._limits.max_wait_ms))
            time.sleep(ms / 1000.0)
            return ActionResult(True, {"ms": ms})
        if typ == "log":
            return ActionResult(True)
        if typ == "done":
            return ActionResult(True, {"reason": action.get("reason")})
        return ActionResult(False, error=f"unsupported {typ}")

    def close(self) -> None:
        return
