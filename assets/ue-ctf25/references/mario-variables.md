# Mario variables and behaviors

Use this reference for changes to Mario's movement, gravity, animation, jumping, swimming, or injury behavior. For shared qualifier fields and frame callbacks, see the [Process Start API](process-start-api.md).

## Mario gravity direction

Mario's Alterable Value `102` controls gravity direction in degrees. Mario's `init` writes the project's default gravity angle. During `frame_start`, Mario's movement behavior reads `102` to normalize `AW` for directional input and recomputes movement direction `202`. Choose the write location based on when those reads must see the new direction. For resets, check Mario initialization and any shared Gravity processing that applies to the selected Mario instances. [Mario initialization](original-code/mario-init.txt) · [Mario movement](original-code/mario-movement.txt) · [Fusion directions and angles](../../ctf25-events/references/directions.md) · [Shared frame timing and resets](engine-conventions.md#frame-timing-and-pause)

## Mario state

| Variable | Zero-based index | Role in supplied behaviors |
|---|---|---|
| AC | 28 | Bubble timer |
| AE | 30 | Pending stomp response set by `mario_stomp` |
| AG | 32 | Suppresses the head-hit sound |
| AH | 33 | Invincibility mode. Comments identify 1 for injury, 2 for star, and 3 for goal invincibility |
| AI | 34 | Invincibility timer |
| AL | 37 | Previous collision animation used to detect size changes |
| AM | 38 | Valid jump request |
| AN | 39 | Repeat-jump lock |
| AO | 40 | Water-entry state |
| AP | 41 | Pipe-related state. Some events require `<= 0`, others require `= 0` |
| AQ | 42 | 0 for normal, 1 for crouched, 2 or higher for stuck/correction |
| AS | 44 | Facing direction, -1 or +1 |
| AT | 45 | Movement-control speed, also used for walking animation |
| AU | 46 | Last physical direction key used for relative left input |
| AV | 47 | Last physical direction key used for relative right input |
| AW | 48 | Gravity direction normalized to [0, 360) degrees |
| AX | 49 | Relative left input |
| AY | 50 | Relative right input |
| AZ | 51 | Delays control updates after a change in gravity direction |

## Behavior notes

- **Movement.** The behavior sets `201 = Max(0, (AT - 1) / 8.0)` and `202 = 102 + 90 * AS`. Reverse input slows AT before changing AS. Walking animation speed also uses AT. The collision-box escape logic runs on `movingblock_fix_end`. [Mario movement](original-code/mario-movement.txt) · [Mario animation](original-code/mario-animation.txt)
- **Jumping and swimming.** Jumping writes `101`. Holding jump increases upward velocity during ascent. Swimming temporarily probes 24 pixels against gravity to choose swimming versus exiting water, then restores position. [Mario movement](original-code/mario-movement.txt)
- **Stomp and injury.** `mario_stomp` sets AE. The frame-end response writes `101 = -9` or `-13` depending on Fire 1. Injury opens the `受伤` flag, and the injury behavior handles power-down, invincibility, and death. [Process End events](original-code/process-end-conversation.txt) · [Mario injury events](original-code/mario-hurt-conversation.txt)
- **Visual synchronization.** The frame-end events synchronize Mario's displayed position, angle, and direction. Check that synchronization when applying a visual override earlier in the frame. [Process End events](original-code/process-end-conversation.txt)
