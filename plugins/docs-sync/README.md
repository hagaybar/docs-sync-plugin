# docs-sync

Detect documentation drift after commits and sync docs with code changes.

## How it works

1. **Hook** — After each `git commit`, the plugin checks which documentation files might be affected by the changed code
2. **Artifact** — Writes analysis to `docs-sync/artifacts/<sha>.json` and prints a summary
3. **Skill** — Run `/docs-sync:update-docs` to review and apply documentation updates

## Setup

1. Enable the plugin in Claude Code
2. Run `/docs-sync:update-docs --init` in your project — this creates a topic map
   and installs the git post-commit hook automatically
3. Commit code as usual — the hook will alert you when docs may need updating

## Topic Map

Each project needs a `docs-sync/topic-map.json` that maps code patterns to doc files. Example:

```json
{
  "config": { "docs_root": "docs" },
  "mappings": [
    { "doc": "api.md", "globs": ["src/api/**"] }
  ]
}
```

Run `/docs-sync:update-docs --init` to generate one automatically.

## Commands

- `/docs-sync:update-docs` — Process pending artifacts and update docs
- `/docs-sync:update-docs --init` — Bootstrap docs-sync for a new project
- `/docs-sync:update-docs --since <sha>` — Sync docs for commits since a SHA
- `/docs-sync:update-docs --doc <file>` — Update a specific doc file
