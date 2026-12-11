# Fusion 2.5 event tools and UE development

This DeepSeek Harness bundle provides two skills:

- **`ctf25-events`** converts Fusion events and object initial values, strings, and flags to editable JSON. It generates new top-level events from templates, verifies clipboard packages, and documents runtime pitfalls such as instance selection and overlap timing.
- **`ue-ctf25`** covers Super Mario Ultra Edition. It includes the UE manual, engine and object conventions, original event captures, and UE-specific templates.

Use `ctf25-events` on its own for general Fusion projects. Load both skills when working on UE events. After generating an event package, paste it into a Fusion test project and check the runtime behavior. Local verification checks the package structure and supported references.
