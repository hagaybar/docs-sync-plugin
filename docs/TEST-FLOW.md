# Docs-Sync End-to-End Test

Run this test after any change to the docs-sync plugin to verify the full flow.

## Prerequisites

- Claude Code session is fresh (restart if plugin hooks.json was modified)
- Project has `docs-sync/topic-map.json`

## Test 1: Unmapped file notification

1. Create a dummy Python file at project root:
   ```bash
   echo "# test" > /home/hagaybar/projects/rare-books-bot/docs_sync_test_dummy.py
   ```
2. Commit it with a non-skipped prefix:
   ```bash
   git add docs_sync_test_dummy.py && git commit -m "fix: docs-sync e2e test"
   ```
3. **Verify in terminal**: You should see `[docs-sync] Commit <sha> has unmapped code files`
4. **Verify artifact**: `ls docs-sync/artifacts/<sha>.json` should exist with `unmapped_files: ["docs_sync_test_dummy.py"]`
5. **Verify notification file**: `cat docs-sync/artifacts/.pending-notification` should contain a one-liner
6. **Verify PreToolUse poll**: Run any Claude tool call — the notification should appear in the conversation and the file should be truncated afterward

## Test 2: Affected docs notification

1. Touch a mapped file (e.g., add a comment to `app/api/main.py`):
   ```bash
   echo "# docs-sync test" >> app/api/main.py
   ```
2. Commit:
   ```bash
   git add app/api/main.py && git commit -m "fix: docs-sync mapped file test"
   ```
3. **Verify**: Notification should say `Affected: chatbot-api.md, streaming.md, architecture.md, metadata-workbench.md`

## Test 3: Skipped commit

1. Commit anything with a `docs:` or `chore:` prefix:
   ```bash
   git commit --allow-empty -m "docs: skip test"
   ```
2. **Verify**: Notification says `Skipped (commit prefix: docs:)`

## Test 4: Archive pruning

1. Check archive dir: `ls docs-sync/artifacts/archive/` (may not exist yet)
2. Run `/update-docs` — it should move processed artifacts into `archive/`
3. Archive should never exceed 25 files

## Cleanup

After testing, revert the test commits:
```bash
git reset HEAD~<N>
git checkout -- app/api/main.py
rm docs_sync_test_dummy.py
```

## Expected architecture

```
Git commit (any source: terminal, IDE, Claude)
  → ~/.git-hooks/post-commit
    → plugin/scripts/docs_sync_hook.py
      → writes docs-sync/artifacts/<sha>.json
      → appends to docs-sync/artifacts/.pending-notification
      → prunes archive/ to 25 files

Next Claude tool call
  → PreToolUse hook (plugin hooks.json)
    → reads .pending-notification
    → displays content in conversation
    → truncates the file
```

## Key paths

| Component | Path |
|-----------|------|
| Plugin root | `~/.claude/plugins/local/docs-sync/` |
| Hook script | `~/.claude/plugins/local/docs-sync/scripts/docs_sync_hook.py` |
| Plugin hooks config | `~/.claude/plugins/local/docs-sync/hooks/hooks.json` |
| Skill definition | `~/.claude/plugins/local/docs-sync/skills/update-docs/SKILL.md` |
| Git hook (global) | `~/.git-hooks/post-commit` |
| Topic map | `docs-sync/topic-map.json` (per project) |
| Artifacts | `docs-sync/artifacts/` (gitignored) |
| Notification file | `docs-sync/artifacts/.pending-notification` |
