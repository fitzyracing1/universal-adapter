# Copyright (c) 2026 Joshua Almeida
"""Interface sketch for the Universal Adapter disclosure (docs/IDEA.md).

This package is a readable reference, not a product. It shows the
adapter contract, the action schema, the loop, logging, and the kill
switch so a skilled reader can reimplement them on a phone, a desktop,
or a robot.
"""

from .actions import Action, ActionResult, parse_action, parse_actions
from .adapter import Adapter, CapabilitySet, Observation, SafetyLimits
from .kill_switch import KillSwitch
from .log import ActionLog
from .loop import Loop, Decision, Policy
from .screen import ScreenAdapter
from .robot import RobotAdapter

__all__ = [
    "Action",
    "ActionResult",
    "parse_action",
    "parse_actions",
    "Adapter",
    "CapabilitySet",
    "Observation",
    "SafetyLimits",
    "KillSwitch",
    "ActionLog",
    "Loop",
    "Decision",
    "Policy",
    "ScreenAdapter",
    "RobotAdapter",
]
