# UE for Clickteam Fusion 2.5

This DeepSeek Harness bundle registers two skills through `ctx.skills`. Both
load on demand in the Web UI or through the model.

| Path | Purpose |
|---|---|
| [ctf25-events](assets/ctf25-events/SKILL.md) | Fusion 2.5 event and object-property JSON, templates, clipboard transport, and validation |
| [ue-ctf25](assets/ue-ctf25/SKILL.md) | Super Mario Ultra Edition engine rules, manual, original captures, and UE templates |

The general skill works on its own. For UE work, use both skills and load
the UE catalog when a recipe needs its movement or sound records.

Use [event JSON](assets/ctf25-events/references/event-ir.md) to edit or generate
events, and [object properties](assets/ctf25-events/references/object-properties.md)
to edit initial values, strings, or flags. The [UE examples](assets/ue-ctf25/examples/README.md)
include recipes and target-project checks.

## Development

This project was developed with the assistance of ChatGPT and DeepSeek models.
