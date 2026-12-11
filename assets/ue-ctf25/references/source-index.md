# Source index

Read the event text for engine semantics. The JSON files in `original-code/` use the shared `cf-cnc-v25-event-ir/1` format. They show event order, hierarchy, object bindings and supported editable fields. To rebuild an edited view, use its exact source from [the manifest](source-manifest.json) with `ctf_event_ir.py build`. Original clipboard exports are preserved byte-for-byte in `original-captures/` with a `.clipboard` extension. The manifest's `file` and `sha256` identify the archived original. `event_view` points to the readable JSON, and `event_source`, when present, points to the extracted event stream used for rebuilding.

## UE templates and shared Fusion tools

- [UE template catalog](record-templates.json) records action bindings and source event indexes.
- [Shared event JSON workflow](../../ctf25-events/references/event-ir.md) covers inspecting, editing, and assembling events. To use the UE templates, pass `--extra-templates ../ue-ctf25/references/record-templates.json` from the shared skill root.
- [UE recipes](../examples/README.md) include mid-air jump and a flag-gated Mario speed test.
- [Fusion-tested full-speed sample](verification-samples/run-fullspeed.json) and its [readback](verification-samples/run-fullspeed-readback.json) keep the exact original captures.

## Manual

- [UE Manual.pdf](UE%20Manual.pdf) — original 22-page manual for Super Mario Ultra Edition 231211.1.
- [Searchable extraction](UE%20Manual-extracted.txt) — contains extraction artifacts; screenshots require the PDF.
- [Source manifest](source-manifest.json) — original filenames, hashes and provenance.

## Engine and Mario

Start with [Mario variables](mario-variables.md) for Mario-specific behavior, the [Process Start API](process-start-api.md) for shared fields and callbacks, or [engine conventions](engine-conventions.md) for frame order, pause, and qualifier inference. Use the event snapshots below to check the relevant implementation.

| Subject | Readable source | Event JSON |
|---|---|---|
| Main-event comments | [Comments](original-code/frame-events-comment-conversation.txt) | User message, transcription |
| Mario init | [Events](original-code/mario-init.txt) | [Event JSON](original-code/mario-init.json) |
| Mario animation | [Events](original-code/mario-animation.txt) | [Event JSON](original-code/mario-animation.json), [events extracted from the whole Behavior](original-code/mario-animation-whole-behavior.json) |
| Mario movement | [Events](original-code/mario-movement.txt) | [Event JSON](original-code/mario-movement.json) |
| Mario injury/invincibility/death | [Recovered events](original-code/mario-hurt-conversation.txt) | Original binary no longer available |
| Process Start Event | [Events](original-code/process-start.txt) | [Event JSON](original-code/process-start.json) |
| Process End Event | [Recovered events](original-code/process-end-conversation.txt) | Original binary no longer available |
| User-verified Always → Mario.BW=1 | Simple assignment test | [Event JSON](original-code/validated-mario-bw1.json) |

The whole Mario animation Behavior also includes a wrapper. The event view covers the embedded event stream, and the manifest points to both the original wrapper and the extracted bytes.

For example, run this from the bundle root to rebuild the Mario movement event view into clipboard JSON.

```powershell
python -B -X utf8 assets/ctf25-events/scripts/ctf_event_ir.py build assets/ue-ctf25/references/original-captures/mario-movement.clipboard assets/ue-ctf25/references/original-code/mario-movement.json "$env:TEMP/mario-movement-candidate.json"
```

The old fixed-name export file was overwritten before Mario injury and Process End were separately archived. Their complete visible event text was recovered from this chat, with whitespace normalized. No original binary was invented for them. The main-event comment is also transcribed from the user's message. These sources support reading and implementation reference; they cannot be imported as their original binary captures.

## Object source snapshots

For explanations of enemy behavior, stomp and parent/child binding, use [object patterns](object-patterns.md).

| Subject | Readable source | Event JSON |
|---|---|---|
| Goomba init | [Events](original-code/goomba-init.txt) | [Event JSON](original-code/goomba-init.json) |
| Goomba attacked | [Events](original-code/goomba-attacked.txt) | [Event JSON](original-code/goomba-attacked.json) |
| Goomba hurt mario | [Events](original-code/goomba-hurt-mario.txt) | [Event JSON](original-code/goomba-hurt-mario.json) |
| Blue flying Koopa init | [Events](original-code/fly-troopa-blue-init.txt) | [Event JSON](original-code/fly-troopa-blue-init.json) |
| Blue flying Koopa attacked | [Events](original-code/fly-troopa-blue-attacked.txt) | [Event JSON](original-code/fly-troopa-blue-attacked.json) |
| New stomp API | [Events](original-code/fly-troopa-blue-stomp.txt) | [Event JSON](original-code/fly-troopa-blue-stomp.json) |
| Track fireball init | [Events](original-code/lavaball-track-init.txt) | [Event JSON](original-code/lavaball-track-init.json) |
| Track fireball hurt mario | [Events](original-code/lavaball-track-hurt-mario.txt) | [Event JSON](original-code/lavaball-track-hurt-mario.json) |
| Track fireball animation / binding | [Events](original-code/lavaball-track-animation.txt) | [Event JSON](original-code/lavaball-track-animation.json) |

Identical Blue Koopa attacked exports share a single source entry.
