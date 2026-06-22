# Third-Party Notice: webnovel-writer consistency engine

The files under `scripts/consistency/` (excluding `oh_compat.py`, `bridge/README.md`, and this notice) are
derived from [webnovel-writer](https://github.com/lingfengQAQ/webnovel-writer) version **6.2.0**.

- **Original project**: webnovel-writer
- **Copyright**: Copyright (C) lingfengQAQ and contributors
- **License**: GNU General Public License v3.0 — see `LICENSE-GPL-3.0`
- **Purpose in oh-story-claudecode**: Story System, write-gate, CHAPTER_COMMIT, state/index/memory projection

Modifications for oh-story-claudecode (zjh branch):

- `oh_compat.py` — MIT-licensed oh-specific path and sentinel adapters (oh-story-claudecode authors)
- `data_modules/webnovel.py` — preflight adapted for oh skill paths and optional project binding
- `bridge/` — placeholder for oh ↔ webnovel integration scripts (Phase 1+)

When distributing this combined work, comply with GPL-3.0 for the vendored subset.
