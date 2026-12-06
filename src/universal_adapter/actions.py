# Copyright (c) 2026 Joshua Almeida
"""Action schema from docs/IDEA.md section 8."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

SCREEN_TYPES = frozenset({
    "screenshot",
    "tap",
    "swipe",
    "hold",
    "gesture",
    "key",
    "type_text",
    "launch_app",
    "wait_frames",
    "move_cursor",
})
MOTOR_TYPES = frozenset({
    "set_wheel_velocity",
    "set_throttle_steering",
    "set_joint_position",
    "set_joint_velocity",
    "set_cartesian",
    "set_gripper",
    "set_pwm",
    "estop",
})
COMMON_TYPES = frozenset({"wait", "log", "done"})
ALL_TYPES = SCREEN_TYPES | MOTOR_TYPES | COMMON_TYPES

# Fields the schema requires for each type (other fields are optional).
REQUIRED = {
    "tap": ("x", "y"),
    "swipe": ("x1", "y1", "x2", "y2"),
    "hold": ("x", "y", "duration_ms"),
    "gesture": ("strokes",),
    "key": ("name",),
    "type_text": ("text",),
    "wait_frames": ("frames",),
    "move_cursor": ("x", "y"),
    "set_wheel_velocity": ("left", "right"),
    "set_throttle_steering": ("throttle", "steering"),
    "set_pwm": ("channel", "duty"),
    "set_gripper": ("opening",),
    "wait": ("ms",),
}


@dataclass(frozen=True)
class Action:
    type: str
    args: Mapping[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self.args.get(key, default)

    def to_json(self) -> dict[str, Any]:
        return {"type": self.type, **dict(self.args)}


@dataclass
class ActionResult:
    accepted: bool
    payload: Any = None
    error: str | None = None

    def to_json(self) -> dict[str, Any]:
        return {"accepted": self.accepted, "payload": self.payload, "error": self.error}


class ActionParseError(ValueError):
    pass


def parse_action(obj: Mapping[str, Any]) -> Action:
    if not isinstance(obj, Mapping) or "type" not in obj:
        raise ActionParseError("action must be an object with a type field")
    typ = obj["type"]
    if typ not in ALL_TYPES:
        raise ActionParseError(f"unknown action type {typ!r}")
    args = {k: v for k, v in obj.items() if k != "type"}
    for key in REQUIRED.get(typ, ()):
        if key not in args:
            raise ActionParseError(f"{typ} is missing {key}")
    # Joint and Cartesian commands need one of two shapes.
    if typ == "set_joint_position" and "joint" not in args and "positions" not in args:
        raise ActionParseError("set_joint_position needs joint+radians or positions")
    if typ == "set_joint_velocity" and "joint" not in args and "velocities" not in args:
        raise ActionParseError("set_joint_velocity needs joint+rad_s or velocities")
    if typ == "set_cartesian" and not any(k in args for k in ("x", "y", "z", "image")):
        raise ActionParseError("set_cartesian needs a pose or an image point")
    if typ == "launch_app" and not any(k in args for k in ("package", "bundle_id", "path")):
        raise ActionParseError("launch_app needs package, bundle_id, or path")
    return Action(typ, args)


def parse_actions(obj: Any) -> list[Action]:
    """Parse {"actions": [...]}, a bare list, or a single action object."""
    if isinstance(obj, list):
        return [parse_action(x) for x in obj]
    if isinstance(obj, Mapping):
        if "actions" in obj and isinstance(obj["actions"], list):
            return [parse_action(x) for x in obj["actions"]]
        if "type" in obj:
            return [parse_action(obj)]
    raise ActionParseError("expected {actions: [...]} or an action object")


def clip_unit(value: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(value)))


def normalised_xy(action: Action, x_key: str = "x", y_key: str = "y") -> tuple[float, float]:
    x = clip_unit(action.get(x_key, 0.0), 0.0, 1.0)
    y = clip_unit(action.get(y_key, 0.0), 0.0, 1.0)
    return x, y
