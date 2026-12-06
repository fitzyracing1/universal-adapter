# Copyright (c) 2026 Joshua Almeida
"""Adapter contract (docs/IDEA.md section 6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, runtime_checkable

from .actions import Action, ActionResult
from .kill_switch import KillSwitch
from .log import ActionLog


@dataclass
class Image:
    name: str
    width: int
    height: int
    mime: str = "image/jpeg"
    data_base64: str = ""


@dataclass
class Observation:
    step: int
    timestamp_ms: int
    goal: str
    images: list[Image] = field(default_factory=list)
    text: str | None = None
    sensors: dict[str, Any] = field(default_factory=dict)
    recent: list[str] = field(default_factory=list)
    capabilities: list[str] = field(default_factory=list)
    limits: dict[str, Any] = field(default_factory=dict)


@dataclass
class CapabilitySet:
    platform: str
    action_types: frozenset[str]
    observation_channels: frozenset[str]
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class SafetyLimits:
    """Hard caps enforced by the adapter, not only by the model."""

    max_gesture_ms: int = 5000
    max_wait_ms: int = 10_000
    max_wait_frames: int = 600
    allowed_keys: frozenset[str] | None = None
    max_wheel: float = 1.0
    max_joint_speed_rad_s: float = 0.5
    max_pwm_duty: float = 0.4
    # Axis-aligned workspace in the adapter's Cartesian frame (metres).
    workspace_min: tuple[float, float, float] | None = None
    workspace_max: tuple[float, float, float] | None = None
    late_policy: str = "stop"  # "stop" for robots, "noop" for screens

    def to_json(self) -> dict[str, Any]:
        return {
            "max_gesture_ms": self.max_gesture_ms,
            "max_wait_ms": self.max_wait_ms,
            "max_wait_frames": self.max_wait_frames,
            "allowed_keys": sorted(self.allowed_keys) if self.allowed_keys is not None else None,
            "max_wheel": self.max_wheel,
            "max_joint_speed_rad_s": self.max_joint_speed_rad_s,
            "max_pwm_duty": self.max_pwm_duty,
            "workspace_min": self.workspace_min,
            "workspace_max": self.workspace_max,
            "late_policy": self.late_policy,
        }


class SafetyError(ValueError):
    pass


@runtime_checkable
class Adapter(Protocol):
    kill_switch: KillSwitch
    log: ActionLog

    def capabilities(self) -> CapabilitySet: ...
    def limits(self) -> SafetyLimits: ...
    def observe(self) -> Observation: ...
    def act(self, action: Action) -> ActionResult: ...
    def close(self) -> None: ...


def refuse_if_killed(adapter: Adapter) -> None:
    if adapter.kill_switch.engaged():
        raise SafetyError("kill switch engaged")


def action_allowed(action: Action, caps: CapabilitySet, limits: SafetyLimits) -> str | None:
    """Return an error string if the action is not allowed, else None.

    `estop` is always allowed. Other types must be in capabilities and
    must pass the numeric caps in limits.
    """
    if action.type == "estop":
        return None
    if action.type not in caps.action_types:
        return f"{action.type} is not in this adapter's capabilities"
    if action.type in {"wait"} and int(action.get("ms", 0)) > limits.max_wait_ms:
        return "wait exceeds max_wait_ms"
    if action.type == "wait_frames" and int(action.get("frames", 0)) > limits.max_wait_frames:
        return "wait_frames exceeds max_wait_frames"
    if action.type in {"hold", "swipe"} and int(action.get("duration_ms") or 0) > limits.max_gesture_ms:
        return "duration_ms exceeds max_gesture_ms"
    if action.type == "key" and limits.allowed_keys is not None:
        if action.get("name") not in limits.allowed_keys:
            return f"key {action.get('name')!r} is not on the allow-list"
    if action.type == "set_pwm" and abs(float(action.get("duty", 0))) > limits.max_pwm_duty:
        return "pwm duty exceeds max_pwm_duty"
    if action.type == "set_cartesian" and limits.workspace_min and limits.workspace_max:
        if "image" not in action.args:
            for i, axis in enumerate(("x", "y", "z")):
                if axis in action.args:
                    v = float(action.get(axis))
                    if v < limits.workspace_min[i] or v > limits.workspace_max[i]:
                        return f"{axis} is outside the workspace"
    return None
