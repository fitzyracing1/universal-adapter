# Copyright (c) 2026 Joshua Almeida
"""Example policies, including a vision-model request shape.

VisionModelPolicy.messages() shows how one observation becomes a
multimodal chat turn (docs/IDEA.md section 7). It does not call a
network by default. ScriptPolicy and a tiny colour-free stub are
enough to exercise the loop offline.
"""

from __future__ import annotations

from .actions import Action, parse_actions
from .adapter import Observation
from .loop import Decision


class ScriptPolicy:
    id = "script"

    def __init__(self, actions: list[Action], done_after: int | None = None):
        self.actions = actions
        self.done_after = done_after
        self._calls = 0

    def decide(self, observation: Observation) -> Decision:
        self._calls += 1
        if self.done_after is not None and self._calls >= self.done_after:
            return Decision(actions=[], done=True, note="script complete")
        return Decision(list(self.actions), note=f"step {observation.step}")


class VisionModelPolicy:
    """Reference for how a VLM is prompted. Wire `complete` to a real client."""

    id = "model"
    system_prompt = (
        "You are driving a machine through a universal adapter, fully "
        "autonomously. Each turn you get one observation: images and a "
        "short sensor summary. Reply with tool calls from the advertised "
        "list, or a JSON block {\"actions\":[...]}. Coordinates in images "
        "are normalised 0..1 (left/top to right/bottom) of that image. "
        "Motor units are those advertised in limits. Actions run immediately "
        "and are logged. Call done when the goal is reached. If you are "
        "unsure on a robot, stop."
    )

    def __init__(self, complete=None):
        self.complete = complete  # optional callable(messages, tools) -> dict

    def messages(self, observation: Observation) -> list[dict]:
        text = [
            f"Goal: {observation.goal}",
            f"Step {observation.step}",
        ]
        if observation.recent:
            text.append("Recent actions: " + "; ".join(observation.recent))
        if observation.text:
            text.append("Text tree:\n" + observation.text[:3000])
        if observation.sensors:
            text.append("Sensors: " + repr(observation.sensors))
        user_content: list[dict] = [{"type": "text", "text": "\n".join(text)}]
        for image in observation.images:
            if image.data_base64:
                url = f"data:{image.mime};base64,{image.data_base64}"
                user_content.append({"type": "image_url", "image_url": {"url": url}})
            else:
                user_content.append({"type": "text", "text": f"[image {image.name} {image.width}x{image.height} omitted]"})
        return [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_content},
        ]

    def decide(self, observation: Observation) -> Decision:
        if self.complete is None:
            return Decision(actions=[], done=True, note="no model wired")
        reply = self.complete(self.messages(observation), observation.capabilities)
        actions: list[Action] = []
        done = False
        note = None
        if isinstance(reply, dict):
            note = reply.get("content") if isinstance(reply.get("content"), str) else None
            for call in reply.get("tool_calls") or []:
                fn = call.get("function") or call
                name = fn.get("name")
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    import json
                    args = json.loads(args)
                if name == "done":
                    done = True
                    note = str(args.get("reason", note))
                    continue
                actions.extend(parse_actions({"type": name, **args}))
            if not actions and isinstance(note, str) and "actions" in note:
                import json
                import re
                block = re.search(r"```(?:actions|json)?\s*\n(.*?)```", note, re.S)
                raw = block.group(1) if block else note
                try:
                    actions.extend(parse_actions(json.loads(raw)))
                except Exception:
                    pass
        return Decision(actions, done=done, note=note)
