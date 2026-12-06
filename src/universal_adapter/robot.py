# Copyright (c) 2026 Joshua Almeida
"""Robot / motor adapter sketch (rover or arm).

A real adapter sends setpoints to a microcontroller or robot
middleware and runs a fast inner controller (PID or vendor
control, 50-500 Hz). The model only produces the setpoints.
If the policy is late or the kill switch is engaged, motion stops.

This sketch keeps last-command state and clips to SafetyLimits so
the loop can be tested without hardware.
"""

from __future__ import annotations

import time

from .actions import MOTOR_TYPES, COMMON_TYPES, Action, ActionResult, clip_unit
from .adapter import CapabilitySet, Image, Observation, SafetyLimits, refuse_if_killed
from .kill_switch import KillSwitch
from .log import ActionLog


class RobotAdapter:
    def __init__(
        self,
        log: ActionLog,
        kill_switch: KillSwitch,
        platform: str = "rover",
        workspace_min: tuple[float, float, float] | None = (0.0, -0.3, 0.0),
        workspace_max: tuple[float, float, float] | None = (0.6, 0.3, 0.5),
    ):
        self.log = log
        self.kill_switch = kill_switch
        self.platform = platform
        self._limits = SafetyLimits(
            late_policy="stop",
            workspace_min=workspace_min,
            workspace_max=workspace_max,
        )
        self.left = 0.0
        self.right = 0.0
        self.joints: dict[str, float] = {}
        self.gripper = 0.0
        self.enabled = False

    def capabilities(self) -> CapabilitySet:
        types = MOTOR_TYPES | COMMON_TYPES
        return CapabilitySet(
            platform=self.platform,
            action_types=types,
            observation_channels=frozenset({"image", "sensors"}),
        )

    def limits(self) -> SafetyLimits:
        return self._limits

    def observe(self) -> Observation:
        return Observation(
            step=0,
            timestamp_ms=int(time.time() * 1000),
            goal="",
            images=[Image(name="front", width=640, height=480)],
            sensors={
                "wheels": {"left": self.left, "right": self.right},
                "joints": dict(self.joints),
                "gripper": self.gripper,
                "enabled": self.enabled,
            },
            capabilities=sorted(self.capabilities().action_types),
            limits=self._limits.to_json(),
        )

    def _stop(self) -> None:
        self.left = 0.0
        self.right = 0.0

    def act(self, action: Action) -> ActionResult:
        if action.type != "estop":
            refuse_if_killed(self)
        typ = action.type
        cap = self._limits.max_wheel
        if typ == "estop":
            self._stop()
            self.enabled = False
            return ActionResult(True, {"stopped": True})
        if typ == "set_wheel_velocity":
            self.left = clip_unit(action.get("left", 0.0), -cap, cap)
            self.right = clip_unit(action.get("right", 0.0), -cap, cap)
            self.enabled = True
            return ActionResult(True, {"left": self.left, "right": self.right})
        if typ == "set_throttle_steering":
            throttle = clip_unit(action.get("throttle", 0.0), -cap, cap)
            steering = clip_unit(action.get("steering", 0.0), -1.0, 1.0)
            # Simple arcade mix, still clipped per wheel.
            self.left = clip_unit(throttle + steering, -cap, cap)
            self.right = clip_unit(throttle - steering, -cap, cap)
            self.enabled = True
            return ActionResult(True, {"left": self.left, "right": self.right})
        if typ == "set_joint_position":
            positions = dict(action.get("positions") or {})
            if "joint" in action.args:
                positions[str(action.get("joint"))] = float(action.get("radians", 0.0))
            self.joints.update({k: float(v) for k, v in positions.items()})
            self.enabled = True
            return ActionResult(True, {"joints": dict(self.joints)})
        if typ == "set_joint_velocity":
            # Sketch: record requested rates only; a real adapter feeds them
            # to the inner controller and still clips to max_joint_speed_rad_s.
            return ActionResult(True, {"velocities": dict(action.args)})
        if typ == "set_cartesian":
            if "image" in action.args:
                return ActionResult(False, error="no camera calibration in this sketch; refuse image-grounded moves")
            pose = {k: action.get(k) for k in ("x", "y", "z", "rx", "ry", "rz", "frame") if k in action.args}
            return ActionResult(True, {"pose": pose})
        if typ == "set_gripper":
            self.gripper = clip_unit(action.get("opening", 0.0), 0.0, 1.0)
            return ActionResult(True, {"opening": self.gripper})
        if typ == "set_pwm":
            duty = clip_unit(action.get("duty", 0.0), -self._limits.max_pwm_duty, self._limits.max_pwm_duty)
            return ActionResult(True, {"channel": action.get("channel"), "duty": duty})
        if typ == "wait":
            ms = max(0, min(int(action.get("ms", 0)), self._limits.max_wait_ms))
            time.sleep(ms / 1000.0)
            return ActionResult(True, {"ms": ms})
        if typ in {"log", "done"}:
            return ActionResult(True)
        return ActionResult(False, error=f"unsupported {typ}")

    def close(self) -> None:
        self._stop()
        self.enabled = False
