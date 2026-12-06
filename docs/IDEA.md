# Universal Adapter: one perception-model-action loop for apps, games, and hardware

Defensive publication / enabling disclosure.

| Field | Value |
| --- | --- |
| Title | Universal Adapter |
| Author | Joshua Almeida |
| Date of disclosure | 6 December 2026 |
| Related embodiment | [fitzyracing1/universal-ai](https://github.com/fitzyracing1/universal-ai), game adapter merged 6 December 2026 |
| This repository | [fitzyracing1/universal-adapter](https://github.com/fitzyracing1/universal-adapter) |
| License | MIT, Copyright (c) 2026 Joshua Almeida |

This document is a dated, enabling disclosure of an idea. It is written so
that a person of ordinary skill in software, accessibility APIs, computer
vision, and basic robot control can build a working system without further
invention. The public GitHub commit that contains this file, the SHA-256
digest of this file, and the concept-hash stamp recorded beside it are the
proof of what was disclosed and when.

## 1. The idea

An AI can drive anything if you add an adapter.

More precisely: a single loop takes a perception of the current world,
gives that perception to a policy (often a vision-language model), and
turns the policy's output into an action. The loop does not know whether
it is playing a game, filling a form, steering a rover, or moving a robot
arm. Only the *adapter* changes. The adapter is the thin layer that (a)
observes the world in a common format and (b) executes actions from a
common schema, subject to safety limits, an append-only log, and a kill
switch.

The idea was first reduced to practice as the "game adapter" in
universal-ai, which already knew nothing about games: it captured a
screenshot, sent the image to a vision model, and performed taps, swipes,
holds, keys, and app launches. This disclosure generalizes that adapter
into a screen adapter for any app or game on a phone or a desktop, a
robot/motor adapter that maps the same model output onto motor or servo
commands, and a general adapter interface so one loop can drive all of
them.

## 2. Field of use

The field is autonomous computer-use and robot-use agents: software that
looks at a scene and acts on it. Typical surfaces include mobile and
desktop graphical user interfaces, video games, wheeled rovers, and
articulated arms. Military weaponization is out of scope of this
disclosure. Nothing here is a design for a weapon. The same loop could
in principle be used on a remotely operated platform for defensive
inspection or hazard clearance; this document does not specify such a
system.

## 3. Background

Most "AI agents" are bound to one surface. A browser agent talks to a
DOM. A game bot talks to an engine or a memory map. A robot stack talks
to ROS topics or a vendor SDK. Each of those bindings is a one-off, so
the same model cannot be moved from a phone game to a desktop app or
from a screen to a chassis without rewriting the agent.

Accessibility services and screen-capture APIs already let software see
and operate a graphical interface at the same layer a human uses.
Vision-language models already accept an image and return a structured
tool call. Robot microcontrollers already accept setpoints and run a
fast inner control loop. The missing piece is not another model. It is
a common adapter contract so the outer loop can stay fixed.

universal-ai (public source, merged 6 December 2026) already demonstrated
the screen side of this on Android. Its game controller captured frames
and dispatched gestures through an AccessibilityService (with
`dispatchGesture` and `takeScreenshot`, and MediaProjection as a
fallback). A `game_loop` action sent each frame to a vision model and
ran the tool call the model returned, at about one action per second,
fully autonomously, with an append-only JSONL action log and a file-based
kill switch. That embodiment is prior art for the screen case. This
document claims the generalization: the loop is independent of the
surface, and a motor adapter is a peer of the screen adapter.

## 4. Summary of the system

The system has five parts.

1. **Adapter.** An object that implements `observe()`, `act(action)`,
   `capabilities()`, safety limits, logging hooks, and a kill switch.
   Concrete adapters include a screen adapter and a robot/motor adapter.
2. **Observation.** A common record: one or more images, optional text
   (accessibility tree, OCR, or other), a sensor map (joint angles, IMU,
   wheel speeds, and similar), the current goal, recent actions, and the
   adapter's capabilities and limits.
3. **Policy.** A function from an observation to a decision (a list of
   actions, plus an optional "done" flag). A vision-language model is
   one policy. A scripted macro and a colour-target heuristic are also
   policies. The loop does not care which policy is used.
4. **Loop.** Repeatedly: check the kill switch; call `observe()`; ask
   the policy to decide; enforce safety limits; call `act()` for each
   allowed action; append a log record; wait so the cycle rate stays
   within the configured limit; stop on "done", on the kill switch, or
   at a maximum step count.
5. **Safety and record.** An append-only log of every observation
   reference and every action. A kill switch that can halt the loop
   between steps and, where possible, during a long-running act. Hard
   limits on workspace, speed, and command magnitude, enforced in the
   adapter, not only in the model.

## 5. Existing embodiment: the universal-ai game adapter

This section describes the 6 December 2026 embodiment in enough detail
that a reader can reimplement it. It is the reduction to practice of
the screen half of the idea.

### 5.1 Capture and actuation on Android

An Android `AccessibilityService` is registered for the app. On API 30
and later, `takeScreenshot` supplies a bitmap of the display. If that
path is unavailable, a `MediaProjection` session (started with a user
consent intent) supplies frames. The frame is downscaled to a maximum
width (a few hundred pixels is enough for a vision model), stored as
row-major ARGB pixels, and lazily JPEG-encoded to Base64 only when a
model needs the image.

Gestures are performed with `dispatchGesture`. Coordinates in the
action schema are normalised to the unit square: `x=0,y=0` is the
top-left of the captured frame, `x=1,y=1` is the bottom-right. The
executor multiplies by the controller's `screenWidth` and `screenHeight`
to obtain display pixels. A tap is a one-point stroke of short duration.
A hold is a one-point stroke of the requested duration. A swipe is a
two-point stroke over `duration_ms`. A multi-finger or multi-step
gesture is a list of strokes, each with its own point list, start time,
and duration, dispatched as one gesture (subject to a small cap such as
ten to twenty strokes). Global actions (back, home, recents,
notifications, quick settings, power dialog, lock screen) are performed
with the accessibility global-action API. An app is launched by package
name, optionally with a specific activity.

On Android 13 and later, an APK installed from outside a store needs
the user to allow restricted settings before the accessibility service
can be switched on. The service can see the whole screen, so a dedicated
test device is the right place to run it.

### 5.2 Actions the embodiment already runs

The embodiment accepts these action types, in addition to a general
autonomous action set (HTTP, files, a JavaScript runner, model prompts,
and so on):

- `screenshot` — capture a frame; the image and an optional
  accessibility text tree are returned to the model.
- `tap` — `x`, `y` in `[0,1]`; optional `count` (2 for a double tap)
  and `duration_ms`.
- `swipe` — `x1,y1` to `x2,y2` in `[0,1]`, over `duration_ms`.
- `hold` — `x`, `y` in `[0,1]`, for `duration_ms`.
- `gesture` — `strokes: [{points: [[x,y], ...], start_ms, duration_ms}]`.
- `key` — a named global action, as listed above.
- `wait_frames` — pause for N display frames, assuming 60 Hz
  (`N * 1000/60` milliseconds, with a modest cap).
- `launch_app` — `package` and optional `activity`.
- `game_loop` — the autonomous play loop described next.

### 5.3 The game loop

`game_loop` takes a `goal` string, an optional `max_steps`, an optional
`rate_hz`, and an optional package name to launch first. Each step:

1. Check the kill switch. If it is engaged, halt.
2. Capture a frame (and optional screen text).
3. Build a model request: a short system prompt, the goal, the step
   number, a summary of recent actions, the screen text tree if any,
   and the frame as a multimodal `image_url` whose URL is
   `data:image/jpeg;base64,...`.
4. Ask the model for exactly one tool call from the in-loop set:
   `tap`, `swipe`, `hold`, `gesture`, `key`, `wait_frames`, or
   `game_done`.
5. Execute the tool call immediately, with no approval step, and
   append it to the log.
6. Sleep so that the step rate is about `rate_hz` (default about 1 Hz,
   which in practice is also limited by model latency to roughly one
   action per second).

If the model server rejects a `tools` field, the loop retries without
it and parses a fenced `actions` or `json` block from the model's
plain text. Policies other than a model are valid: a scripted list of
actions, or a colour-target policy that taps the centroid of pixels
near a given RGB colour, were used to test the loop without a live
model.

### 5.4 Logging and the kill switch

Every action is written to an append-only JSONL file in app-private
storage (for example `files/logs/actions.jsonl`). Each line has at
least: a sequence number, a UTC ISO-8601 time, an epoch millisecond
time, a source, the action type, inputs, a status (`ok`, `error`, or
`halted`), a result or error, and a duration. The file is opened only
for append. Actions are not allowed to overwrite it. Long fields are
clipped.

The kill switch is a file such as `files/autonomy.disabled`. The
executor checks it before starting work and between actions. If the
file is present, the loop stops. That is a software e-stop. On a
robot adapter, a hardware e-stop is required as well, as described
below.

### 5.5 Limits of the embodiment, which the generalization inherits

- The loop as tested runs while the host app is open.
- API keys in a debug build may be stored unencrypted; that is an
  implementation choice, not a requirement of the idea.
- About one action per second is the practical rate with a remote
  vision model. That is enough for menus, forms, puzzle games, and
  turn-based games, and too slow for twitch aiming.
- A scripted or colour-target policy can be tested without a model.
  A live model playing a commercial game was not required to reduce
  the idea to practice.
- Online games with anti-cheat systems can ban accounts that use
  bots. This disclosure does not recommend, and does not describe how
  to evade, those systems.

## 6. The general adapter interface

The following contract is normative. A working sketch in Python is in
`src/universal_adapter/` in this repository. Other languages are
equivalent if they preserve the methods and the action schema.

### 6.1 Methods

**`capabilities() -> CapabilitySet`**

Returns the action types and observation channels this adapter
supports, a platform tag (`android_screen`, `desktop_screen`,
`rover`, `arm`, or a similar label), and any extra limits. The policy
and the loop use this to advertise only tools the adapter can run and
to refuse the rest.

**`observe() -> Observation`**

Returns the current world state in the common observation record
(section 7). The adapter decides how to produce it: a screenshot, one
or more camera images, a joint-state map, an accessibility tree, or a
combination. Images should already be downscaled to a maximum width
suitable for a vision model (a default of 512 to 768 pixels is
practical). `observe()` must be safe and side-effect free: it does
not move a motor or click a screen.

**`act(action) -> ActionResult`**

Executes one action from the schema in section 8. It returns whether
the underlying system accepted the command, an optional result
payload, and any error. It must check the kill switch and the safety
limits before issuing a command, and again during a long-running
command if it can be interrupted. It must not wait for a model. It
may run a fast inner controller (for example a PID toward a joint
setpoint) and return when the command is accepted or when a short
timeout expires, as documented by the adapter.

**`limits() -> SafetyLimits`**

Returns the hard limits the adapter will enforce: maximum gesture
duration, allowed key names, workspace bounds, maximum linear and
angular velocity, maximum joint speed, maximum PWM duty, and so on.
The loop also consults these limits before calling `act()`. The
adapter enforces them again, because the loop must not be the only
gate.

**`kill_switch` and `log`**

The adapter is constructed with a `KillSwitch` and an `ActionLog`.
The loop and the adapter both consult the kill switch. The loop
writes log records; the adapter may write additional records for
low-level events (for example "e-stop engaged", "limit clip").

An optional `close()` releases capture sessions, accessibility
connections, or motor enables, and should command a safe stop on a
robot adapter.

### 6.2 Kill switch

A `KillSwitch` is `engaged()` or not. The default software
implementation is the presence of a file, for example
`autonomy.disabled` in a configured directory. Touching the file
engages it; removing the file clears it. Other implementations are
valid and should be used where they are safer:

- a dedicated key, notification action, or on-screen control;
- a hardware e-stop input on a robot, polled or interrupted at a
  high rate;
- a remote heartbeat: if the operator channel goes quiet, the
  switch is engaged.

The rule is the same in every case: if the switch is engaged, the
loop stops scheduling actions and the adapter commands a safe stop
(release the pointer, zero wheel velocities, hold or drop an arm to
a configured safe pose, open or leave a gripper as configured).

### 6.3 Action log

An `ActionLog` is an append-only JSONL writer. Each record includes
at least:

```json
{
  "seq": 1,
  "time": "2026-12-06T08:00:00Z",
  "epoch_ms": 1796515200000,
  "source": "loop",
  "action": "tap",
  "inputs": {"x": 0.42, "y": 0.61},
  "status": "ok",
  "result": {"accepted": true},
  "error": null,
  "duration_ms": 83
}
```

The file is opened only for append. No action type may truncate or
rewrite it. Fields over a configured length are clipped and marked
truncated. This log is part of the safety case and part of the audit
trail for the idea: autonomy without a record is not the system
disclosed here.

## 7. Observations: how frames and sensor data become model input

An `Observation` is a language-independent record with these fields:

- `step` — integer step index in the current loop.
- `timestamp_ms` — wall-clock time, milliseconds since the Unix epoch.
- `goal` — the operator's goal string for this run.
- `images` — a list of images. Each image has a `name` (for example
  `screen`, `front`, `wrist`), `width`, `height`, `mime` (usually
  `image/jpeg`), and `data` as Base64, or a lazily computed equivalent.
- `text` — optional string: accessibility node tree, OCR, or other
  text the adapter can extract cheaply.
- `sensors` — a JSON object of numeric or short structured readings:
  joint positions and velocities, IMU, wheel odometry, gripper
  opening, battery, bumper contacts, and similar. Keep it small.
- `recent` — short string summaries of the last few actions, so the
  policy has short-term memory without reading the whole log.
- `capabilities` and `limits` — a copy or digest of what the adapter
  can do, so a model does not invent unsupported tools.

A vision-language policy turns that record into a single chat turn:

1. A system prompt that states the role, the coordinate convention
   (unit square for images; SI units for motors, as advertised), the
   allowed tools, and that actions run immediately and are logged.
2. A user text part: the goal, the step, recent actions, the text
   tree if any, and a compact JSON rendering of `sensors`.
3. One user image part per image, as
   `data:<mime>;base64,<data>` in an `image_url` (or the equivalent
   field of another model API).

The policy must return structured actions: either native tool calls
or a fenced JSON block of the form `{"actions":[...]}`. The loop
parses them with the same schema the adapter uses. A non-model policy
may ignore the images and read `sensors` or pixel buffers directly,
which is useful for tests.

Coordinate convention for any image-grounded action (taps, clicks,
pixel targets, "touch this point on the camera image"): normalised
`x,y` in `[0,1]` relative to that named image, not relative to a
raw sensor resolution the model never saw. The adapter maps those
numbers onto display pixels or, for a camera-to-robot embodiment,
through a calibrated camera model onto a plane or a depth reading.
If no calibration is available, a robot adapter should refuse
image-grounded Cartesian moves and accept only joint or vehicle
setpoints.

## 8. Action schema

Actions are JSON objects with a `type` field and type-specific
fields. Unknown types are errors. The loop filters the advertised
tool list to `capabilities()`. The lists below are the disclosed
core set. Adding a type is allowed; removing the safety rules is
not.

### 8.1 Screen actions

These are the universal-ai game actions, extended slightly so a
desktop adapter can type and use a keyboard.

| type | fields | meaning |
| --- | --- | --- |
| `screenshot` | `max_width?` | Capture; return images and text in the result (also used outside a loop). |
| `tap` | `x, y, count?, duration_ms?, button?` | Click or touch at a normalised point. `button` is for a mouse (left, right, middle). |
| `swipe` | `x1, y1, x2, y2, duration_ms?` | Drag or swipe. |
| `hold` | `x, y, duration_ms` | Press and hold. |
| `gesture` | `strokes` | Multi-touch / multi-step path, same stroke schema as section 5.2. |
| `key` | `name` | A named global or key-code action (back, home, enter, escape, and platform-specific names advertised in `capabilities()`). |
| `type_text` | `text` | Insert text through the IME or typable keyboard events. |
| `launch_app` | `package?, activity?, bundle_id?, path?` | Start an app by the identifier the platform uses. |
| `wait_frames` | `frames` | Pause at a nominal 60 Hz, with a cap. |
| `move_cursor` | `x, y` | Move a pointer without clicking (desktop). |

### 8.2 Motor and robot actions

The model does not write raw current loops. It writes setpoints. The
adapter's inner controller, running at tens to hundreds of hertz,
tracks those setpoints and enforces limits.

| type | fields | meaning |
| --- | --- | --- |
| `set_wheel_velocity` | `left, right` | Differential-drive velocities, normalised to `[-1, 1]` or in m/s if the adapter advertises SI units. |
| `set_throttle_steering` | `throttle, steering` | Ackermann or similar, each in `[-1, 1]`. |
| `set_joint_position` | `joint, radians` or `positions` | One joint or a map of joint name to angle. |
| `set_joint_velocity` | `joint, rad_s` or `velocities` | Joint velocity setpoints. |
| `set_cartesian` | `x, y, z, rx?, ry?, rz?, frame?, image?` | End-effector pose in a named frame. If `image` is set, `x,y` may be a pixel in that image and the adapter must have a calibration; otherwise it refuses. |
| `set_gripper` | `opening` | `0` closed to `1` open, or a named width the adapter advertises. |
| `set_pwm` | `channel, duty` | Low-level duty cycle, always clipped to `limits()`. Prefer the higher-level commands above. |
| `estop` | (none) | Immediate safe stop. Always allowed, even if other actions are disabled. |

### 8.3 Common actions

| type | fields | meaning |
| --- | --- | --- |
| `wait` | `ms` | Pause, capped. |
| `log` | `message` | Write a note to the action log. |
| `done` | `reason?` | End the loop. The policy may also set a done flag beside the action list. |

## 9. Timing and latency

A remote vision-language model typically takes 0.5 to 3 seconds for
one turn. The disclosed loop is therefore a *slow outer loop*, on
the order of one action per second. That is a property of the
system, not a defect to be hidden.

Implications a builder must respect:

- **Screen and games.** The loop is suitable for menus, forms,
  turn-based and puzzle games, and slow action games. It is not
  suitable for frame-perfect or twitch control. Do not advertise
  otherwise.
- **Robots.** The model must not be the 1 kHz current controller.
  The adapter holds the last safe setpoint (or a zero/hold setpoint
  if the policy is late — the safer default for a rover or an arm
  is to stop, not to keep the last motion command). An inner PID or
  vendor controller tracks setpoints at 50 to 500 Hz, independent of
  the model.
- **Configuration.** The loop accepts `rate_hz` (an upper bound,
  default 1), `max_steps`, and `decide_timeout_ms`. If the policy
  exceeds the timeout, the loop treats the step as a missed decision:
  log an error, apply the late-policy behaviour (stop on a robot,
  no-op on a screen), and continue or halt as configured.
- **Capture cost.** Downscale before encode. Do not block actuation
  on a full-resolution PNG. JPEG at quality 60 to 80, width 512 to
  768, is a reasonable default.
- **Multiple images.** A wrist camera plus a scene camera are useful
  on an arm. Send both. Budget latency accordingly.

## 10. Safety

Safety is part of the invention as disclosed, not an optional
afterthought.

1. **Kill switch.** Software file and, on hardware, a real e-stop.
   Checked before every `act()` and on a fast poll for motion.
2. **Append-only log.** Every decision and act is recorded, as in
   section 6.3.
3. **Adapter-enforced limits.** Workspace axis-aligned bounds for
   Cartesian motion. Maximum wheel speed, joint speed, and PWM duty.
   Maximum gesture duration. An allow-list of key names and launch
   targets if the operator supplies one. Limits clip or refuse; they
   never silently scale a command past the cap without a log record.
4. **Test devices.** A screen adapter, especially an accessibility
   service that can see every window, should run on a dedicated test
   phone or a throwaway desktop profile, not on a daily-driver device
   that holds personal accounts and mail.
5. **Anti-cheat and terms of use.** Using this loop on a networked
   game or a commercial app may violate that service's terms and can
   lead to a ban. This disclosure does not describe evasion of
   anti-cheat, hidden injection, or memory tampering. The adapter
   operates at the same layer a human uses: pixels in, gestures or
   permitted motor commands out.
6. **Autonomy without approval.** The 6 December 2026 embodiment runs
   model tool calls immediately. That is a deliberate design. The
   compensating controls are the kill switch, the log, the limits,
   and the choice of test hardware. A later product may add approval
   gates; the core idea does not require them, and the first
   embodiment does not have them.
7. **Enable and disable of motors.** A robot adapter should not
   energise actuators until an explicit, out-of-band enable (a key
   the operator holds, a hardware switch). Losing that enable is an
   e-stop.
8. **No weaponization.** Do not attach this loop to a weapon or to
   a platform whose purpose is to harm people. That use is outside
   this disclosure.

## 11. How to build it

A skilled reader can follow these steps.

### 11.1 Implement the interface

Copy or reimplement the types in `src/universal_adapter/`. In any
language, you need: `Observation`, `Action` (a typed JSON object),
`ActionResult`, `CapabilitySet`, `SafetyLimits`, `KillSwitch`,
`ActionLog`, `Adapter`, `Policy`, and `Loop`. The loop is about
forty lines: the pseudo-code in `src/universal_adapter/loop.py` is
the reference.

### 11.2 Build a screen adapter

On Android, follow section 5: an AccessibilityService for gestures
and screenshots, MediaProjection as a fallback, normalised
coordinates, launch by package name. On a desktop:

- **Observe.** Capture the target window or the whole display with
  the platform screenshot API. Optionally dump the accessibility
  tree (UI Automation on Windows, the Accessibility APIs on macOS,
  AT-SPI on Linux). Downscale and JPEG-encode as above.
- **Act.** Move and click the pointer; inject key events; type text.
  Prefer accessibility actions (press a named button) when the tree
  is reliable, and fall back to coordinates when it is not. The
  schema does not have to change.

Wire `screenshot`, `tap`, `swipe`, `hold`, `key`, `type_text`,
`launch_app`, `wait_frames`, and `move_cursor`. Put the same
`KillSwitch` and `ActionLog` in the constructor.

### 11.3 Build a robot or motor adapter

Pick one vehicle or arm you already can command from a serial port,
a microcontroller board, or a robot middleware.

- **Observe.** Grab a camera frame (USB camera, phone camera if the
  phone is mounted on the chassis, or a wrist camera). Read the
  sensors you already have (wheel encoders, IMU, joint encoders,
  gripper width). Fill `images` and `sensors`.
- **Act.** Map `set_wheel_velocity` or `set_joint_position` onto
  your existing command packet. Run or reuse an inner controller at
  a high rate. Clip to `limits()`. Implement `estop` first and test
  it before any autonomous loop.
- **Late policy.** If the next model result is late, command zero
  velocity or a hold pose.

Do not invent a new control law to prove the idea. The invention is
the adapter mapping, not a new motor controller.

### 11.4 Plug in a policy

For a first test, use a scripted policy (always the same action
list) or a colour-target policy (tap or drive toward a coloured
blob in the frame). Then connect any OpenAI-compatible vision
model: send the observation as in section 7, advertise the tools
that `capabilities()` supports, parse tool calls or a fenced JSON
block, and return them as `Action` objects. The loop is unchanged.

### 11.5 Run the loop

```text
adapter = ScreenAdapter(...) or RobotAdapter(...)
policy = VisionModelPolicy(model, tools=adapter.capabilities())
Loop(
    adapter=adapter,
    policy=policy,
    log=ActionLog(path),
    kill_switch=KillSwitch(path),
    rate_hz=1.0,
    max_steps=200,
).run(goal="Open the settings app and toggle Wi-Fi")
```

Confirm in the JSONL log that each step recorded an observation
reference and an action. Engage the kill switch mid-run and confirm
that motion stops.

## 12. Concrete embodiments

### 12.1 Phone game (already built)

Install the universal-ai Android app on a test phone. Enable the
accessibility service (and, on Android 13+, allow restricted
settings). Optionally grant MediaProjection. Place a seed or invoke
`game_loop` with a goal such as "play the built-in test game until
the target is reached". The loop captures frames, queries a policy,
and taps through `dispatchGesture`. This embodiment is in
[fitzyracing1/universal-ai](https://github.com/fitzyracing1/universal-ai)
as of 6 December 2026.

### 12.2 Desktop app

Run the same loop on a laptop. The screen adapter captures a window
(for example a settings panel, a spreadsheet, or a local puzzle
game) and issues mouse and keyboard events. A goal such as "export
this document as CSV" is enough to exercise `tap`, `type_text`, and
`key`. Use a dedicated OS user or a virtual machine. Do not point
the adapter at a session that holds production credentials.

### 12.3 Rover

Mount a camera on a small differential-drive rover (including a
simple "phone-robot", where the phone is both the computer and the
camera, and a microcontroller drives the wheels). The robot adapter
publishes the camera image plus battery and encoder readings as the
observation. The policy returns `set_wheel_velocity` or
`set_throttle_steering` to chase a coloured marker across a floor,
or to follow a taped line, at a walk-level speed cap. The inner
controller updates the motors many times per second. If the model
is late or the kill switch is engaged, both wheel setpoints go to
zero. A bumper or a timeout can also engage the kill switch.

### 12.4 Robot arm

A 4- to 6-axis arm with a gripper and a camera (scene and/or wrist)
is observed as images plus a `sensors.joints` map. The policy
returns `set_joint_position` or a calibrated `set_cartesian` to
approach an object, then `set_gripper` to close, then a retract
pose. The adapter refuses Cartesian targets outside a configured
axis-aligned box above the table, and refuses joint speeds above a
low cap. `estop` and a hardware switch drop or hold the arm in a
safe pose, as the builder configures and tests before any model is
connected. A scripted policy that moves to a known pose and back is
the first test; a vision policy that picks a single marked block is
the second.

## 13. Alternatives and scope

The idea is not limited to Android, to OpenAI-compatible APIs, to
JPEG frames, or to the exact action names above. Equivalents that
still fall within this disclosure include: a policy that runs on
the device; a policy that is not a neural network; an adapter for a
browser that observes a framebuffer rather than the DOM (or that
observes both); an adapter for a second arm or a mobile manipulator
that combines the rover and arm action sets; and a loop that
multiplexes two adapters in sequence (for example, a phone screen
adapter that starts a robot app, then a motor adapter that drives
the chassis).

What is essential is the split: one perception-model-action loop,
a common observation and action schema, and interchangeable
adapters that enforce limits, logging, and a kill switch. What is
not essential is any particular model vendor, game title, or robot
brand.

## 14. What this document does not claim

- It does not claim a new vision-language model, a new motor
  controller, or a new accessibility API.
- It does not claim real-time twitch performance.
- It does not claim a method of evading anti-cheat, DRM, or
  authentication.
- It does not disclose any private infrastructure, addresses,
  account names, or credentials.
- It does not describe a weapon or a method of harming people.

## 15. Proof of this disclosure

The SHA-256 digest of the exact UTF-8 bytes of this file, a
concept-hash (meaning fingerprint) of its text computed with
[fitzyracing1/concept-hash](https://github.com/fitzyracing1/concept-hash)
v0.1.0, and an ed25519 provenance stamp, are recorded in
`proofs/disclosure.stamp.json`. A verifier is at
`scripts/verify_proof.py`. The public GitHub history of this
repository is itself a dated record. If an OpenTimestamps proof is
present (`proofs/disclosure.stamp.json.ots`), it anchors a digest
of the stamp to a public calendar; that file may start as a pending
attestation and can be upgraded later.

To verify later: check out this commit, run
`python3 scripts/verify_proof.py`, and confirm that the SHA-256 of
`docs/IDEA.md` matches the stamp and that the stamp signature is
valid.

---

End of disclosure. Dated 6 December 2026. Author: Joshua Almeida.
