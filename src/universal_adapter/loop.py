# Copyright (c) 2026 Joshua Almeida
"""The perception-model-action loop (docs/IDEA.md sections 4 and 11)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

from .actions import Action, ActionResult
from .adapter import Adapter, Observation, SafetyError, action_allowed, refuse_if_killed


@dataclass
class Decision:
    actions: list[Action] = field(default_factory=list)
    done: bool = False
    note: str | None = None


class Policy(Protocol):
    id: str

    def decide(self, observation: Observation) -> Decision: ...


class Loop:
    def __init__(
        self,
        adapter: Adapter,
        policy: Policy,
        rate_hz: float = 1.0,
        max_steps: int = 200,
        decide_timeout_ms: int = 15_000,
    ):
        self.adapter = adapter
        self.policy = policy
        self.rate_hz = max(0.05, float(rate_hz))
        self.max_steps = int(max_steps)
        self.decide_timeout_ms = decide_timeout_ms
        self._recent: list[str] = []

    def run(self, goal: str) -> str:
        """Run until done, kill switch, error, or max_steps. Returns a reason."""
        period = 1.0 / self.rate_hz
        caps = self.adapter.capabilities()
        limits = self.adapter.limits()
        for step in range(1, self.max_steps + 1):
            started = time.monotonic()
            if self.adapter.kill_switch.engaged():
                self.adapter.log.append("loop", {"step": step}, "halted", error="kill switch")
                self._safe_stop()
                return "kill switch"
            obs = self.adapter.observe()
            obs.step = step
            obs.goal = goal
            obs.recent = list(self._recent)
            obs.capabilities = sorted(caps.action_types)
            obs.limits = limits.to_json()
            try:
                decision = self.policy.decide(obs)
            except Exception as exc:  # policy failure is a missed decision
                self.adapter.log.append("decide", {"step": step}, "error", error=str(exc))
                if limits.late_policy == "stop":
                    self._safe_stop()
                    return f"policy error: {exc}"
                decision = Decision(actions=[], note=f"policy error: {exc}")
            if decision.done or any(a.type == "done" for a in decision.actions):
                reason = decision.note or next((a.get("reason") for a in decision.actions if a.type == "done"), "done")
                self.adapter.log.append("done", {"step": step, "reason": reason}, "ok")
                self._safe_stop()
                return str(reason or "done")
            for action in decision.actions:
                if action.type == "done":
                    continue
                try:
                    refuse_if_killed(self.adapter)
                    reason = action_allowed(action, caps, limits)
                    if reason:
                        self.adapter.log.append(action.type, action.to_json(), "error", error=reason)
                        continue
                    t0 = time.monotonic()
                    result: ActionResult = self.adapter.act(action)
                    dt = int((time.monotonic() - t0) * 1000)
                    status = "ok" if result.accepted else "error"
                    self.adapter.log.append(
                        action.type, action.to_json(), status,
                        result=result.to_json(), error=result.error, duration_ms=dt,
                    )
                    self._recent.append(action.type)
                    self._recent = self._recent[-5:]
                except SafetyError as exc:
                    self.adapter.log.append(action.type, action.to_json(), "halted", error=str(exc))
                    self._safe_stop()
                    return str(exc)
            elapsed = time.monotonic() - started
            if elapsed < period:
                time.sleep(period - elapsed)
        self._safe_stop()
        return "max_steps"

    def _safe_stop(self) -> None:
        """Ask the adapter to stop motion if it understands estop."""
        caps = self.adapter.capabilities()
        if "estop" in caps.action_types:
            try:
                self.adapter.act(Action("estop", {}))
            except Exception:
                pass
