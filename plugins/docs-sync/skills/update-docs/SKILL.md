---
name: update-docs
description: Update project documentation based on recent code changes. Use when the docs-sync hook reports affected docs, when you want to sync docs after a series of commits, or when bootstrapping docs-sync for a new project. Trigger on /update-docs or when the post-commit hook suggests running it.
---

# Update Documentation

Sync project documentation with recent code changes. Works in two modes:
artifact-driven (after the post-commit hook) or manual (from git history).

## Arguments

- `--init` — Bootstrap docs-sync for the current project (create topic-map.json)
- `--since <commit>` — Sync docs for all commits since the given SHA
- `--doc <filename>` — Only update a specific doc file
- (no args) — Read pending artifacts from docs-sync/artifacts/ and process them

## Init Mode (`/update-docs --init`)

When `--init` is passed:

1. Check if `docs-sync/topic-map.json` already exists. If so, report and stop.
2. Scan the project for markdown documentation directories (look for `docs/`,
   `docs/current/`, `documentation/`, `reference/`, or any directory with 3+
   `.md` files).
3. Scan the codebase structure — list top-level directories and key source files.
4. Read any existing CLAUDE.md or similar project config for topic registries.
5. Propose a topic-map.json linking discovered docs to code areas.
6. Present the proposed map to the user for approval.
7. Write `docs-sync/topic-map.json` and create `docs-sync/artifacts/`.
8. Add `docs-sync/artifacts/` to `.gitignore` if not already present.
9. **Install the git post-commit hook** by running:
   `python3 <plugin-dir>/scripts/install_hook.py`
   where `<plugin-dir>` is the base directory for this skill (shown above the
   skill title). The script auto-detects the correct hooks directory (respects
   `core.hooksPath`), resolves `docs_sync_hook.py` relative to itself, and is
   idempotent. Report the output to the user.
10. Report: "docs-sync initialized. The post-commit hook will now detect
    documentation changes for this project."

## Artifact-Driven Mode (default)

When invoked without arguments:

1. Look for pending artifacts in `docs-sync/artifacts/`.
2. If no artifacts found, check the last 5 commits for changes that would
   affect docs (run the same matching logic as the hook).
3. For each affected doc:
   a. Read the actual git diff: `git show <commit> -- <matched-files>`
   b. Read the current doc file from disk.
   c. Determine what changed semantically:
      - New function, endpoint, parameter, or config option?
      - Changed behavior or return values?
      - Removed or renamed feature?
      - Changed file paths or module structure?
   d. Make targeted edits to the doc. Only change sections relevant to the
      diff. Do not rewrite unchanged sections.
   e. Update the `Last verified: YYYY-MM-DD` header to today's date.
4. For unmapped files:
   a. Read the file to understand its purpose.
   b. Decide: extend an existing doc OR create a new topic file.
   c. If creating a new doc: write it, add to topic-map.json, and update
      the Topic Registry in CLAUDE.md (if one exists).
5. **Archive processed artifacts:**
   a. Move all processed artifact files from `docs-sync/artifacts/` to
      `docs-sync/artifacts/archive/` (create the directory if needed).
   b. Prune the archive to keep only the **25 most recent** files (by mtime).
      Delete any older files.
6. Report all changes made. Do not commit — leave changes unstaged for user
   review.

## Manual Mode (`--since`)

When `--since <commit>` is passed:

1. Run `git log --oneline <commit>..HEAD` to list commits in range.
2. For each commit, get changed files and match against topic map.
3. Merge all affected docs into a deduplicated set.
4. Process each affected doc as in artifact-driven mode, but read the
   combined diff: `git diff <commit>..HEAD -- <matched-files>`
5. Process unmapped files from the combined diff.
6. Report all changes made.

## Single-Doc Mode (`--doc`)

When `--doc <filename>` is passed:

1. Find the doc in the topic map.
2. Get the code files mapped to it.
3. Read the recent diff for those files (last 10 commits).
4. Update the doc based on the diff.

## Guardrails

- ALWAYS read the real git diff before editing any doc. Never work from memory
  or conversation context.
- ALWAYS read the current doc file from disk before editing.
- NEVER auto-commit. Leave all changes unstaged.
- NEVER modify code files. Only modify documentation and topic-map.json.
- When uncertain whether a change warrants a doc update, err on the side of
  updating — stale docs are worse than verbose docs.
- Keep edits surgical. If a function signature changed, update the doc section
  about that function. Don't rewrite the entire doc.
