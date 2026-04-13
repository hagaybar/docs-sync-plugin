#!/usr/bin/env python3
"""Install the docs-sync git post-commit hook.

Detects the correct hooks directory (respects core.hooksPath),
resolves docs_sync_hook.py relative to this script, and creates
or updates the post-commit hook. Idempotent — safe to run multiple times.
"""

import os
import stat
import subprocess
import sys
from pathlib import Path

MARKER_START = "# >>> docs-sync post-commit hook >>>"
MARKER_END = "# <<< docs-sync post-commit hook <<<"


def get_hooks_dir() -> Path:
    """Get the git hooks directory, respecting core.hooksPath."""
    try:
        custom = subprocess.run(
            ["git", "config", "core.hooksPath"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return Path(custom).expanduser()
    except subprocess.CalledProcessError:
        pass

    try:
        repo_root = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        return Path(repo_root) / ".git" / "hooks"
    except subprocess.CalledProcessError:
        print("Error: not inside a git repository.", file=sys.stderr)
        sys.exit(1)


def get_hook_script_path() -> Path:
    """Resolve docs_sync_hook.py relative to this script."""
    return Path(__file__).resolve().parent / "docs_sync_hook.py"


def build_hook_block(hook_script: Path) -> str:
    """Build the docs-sync section for the post-commit hook."""
    return (
        f"{MARKER_START}\n"
        f"python3 \"{hook_script}\" 2>/dev/null || true\n"
        f"{MARKER_END}"
    )


def install(hooks_dir: Path | None = None) -> dict:
    """Install the post-commit hook. Returns a result dict.

    Result keys:
        action: "created" | "updated" | "already_current"
        hooks_dir: str — resolved hooks directory
        hook_script: str — path to docs_sync_hook.py
        post_commit: str — path to the post-commit file
    """
    hook_script = get_hook_script_path()
    if not hook_script.exists():
        print(f"Error: {hook_script} not found.", file=sys.stderr)
        sys.exit(1)

    if hooks_dir is None:
        hooks_dir = get_hooks_dir()
    hooks_dir.mkdir(parents=True, exist_ok=True)

    post_commit = hooks_dir / "post-commit"
    new_block = build_hook_block(hook_script)

    if post_commit.exists():
        content = post_commit.read_text()

        if MARKER_START in content:
            # Replace existing docs-sync block (update path if changed)
            import re
            pattern = re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END)
            updated = re.sub(pattern, new_block, content, flags=re.DOTALL)
            if updated == content:
                return {
                    "action": "already_current",
                    "hooks_dir": str(hooks_dir),
                    "hook_script": str(hook_script),
                    "post_commit": str(post_commit),
                }
            post_commit.write_text(updated)
            return {
                "action": "updated",
                "hooks_dir": str(hooks_dir),
                "hook_script": str(hook_script),
                "post_commit": str(post_commit),
            }
        else:
            # Append to existing hook
            content = content.rstrip("\n") + "\n\n" + new_block + "\n"
            post_commit.write_text(content)
            action = "updated"
    else:
        # Create new hook file
        content = "#!/bin/bash\n\n" + new_block + "\n"
        post_commit.write_text(content)
        action = "created"

    # Ensure executable
    st = post_commit.stat()
    post_commit.chmod(st.st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    return {
        "action": action,
        "hooks_dir": str(hooks_dir),
        "hook_script": str(hook_script),
        "post_commit": str(post_commit),
    }


def main() -> None:
    result = install()
    action = result["action"]
    if action == "already_current":
        print(f"[docs-sync] Hook already installed and up to date at {result['post_commit']}")
    elif action == "updated":
        print(f"[docs-sync] Updated post-commit hook at {result['post_commit']}")
        print(f"  Script: {result['hook_script']}")
    else:
        print(f"[docs-sync] Created post-commit hook at {result['post_commit']}")
        print(f"  Script: {result['hook_script']}")


if __name__ == "__main__":
    main()
