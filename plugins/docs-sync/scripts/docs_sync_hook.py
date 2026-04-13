#!/usr/bin/env python3
"""PostCommit hook: detect which docs need updating after a commit.

Reads docs-sync/topic-map.json from the project root, matches committed files
against glob patterns, writes a JSON artifact, and prints a summary.
Never modifies repo files. Safe to install globally — exits silently if no
topic-map.json is found.
"""

import fnmatch
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def find_project_root() -> str | None:
    """Find git repo root via git rev-parse."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=True,
        )
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def load_topic_map(project_root: str) -> dict | None:
    """Load topic-map.json from the project. Returns None if not found."""
    path = os.path.join(project_root, "docs-sync", "topic-map.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def should_skip_commit(message: str, topic_map: dict) -> str | None:
    """Return skip reason if commit should be skipped, None otherwise."""
    prefixes = topic_map.get("config", {}).get(
        "skip_prefixes", ["docs:", "chore:", "style:", "test:"]
    )
    msg = message.strip().lower()
    for prefix in prefixes:
        if msg.startswith(prefix.lower()):
            return f"commit prefix: {prefix}"
    return None


def match_files_to_docs(changed_files: list[str], topic_map: dict) -> list[str]:
    """Match changed files against topic map, return affected doc names."""
    mappings = topic_map.get("mappings", {})
    affected = set()
    for doc_name, patterns in mappings.items():
        for pattern in patterns:
            for changed in changed_files:
                if fnmatch.fnmatch(changed, pattern):
                    affected.add(doc_name)
    return sorted(affected)


def detect_unmapped_files(changed_files: list[str], topic_map: dict) -> list[str]:
    """Find code files not covered by any mapping pattern."""
    extensions = topic_map.get("config", {}).get(
        "code_extensions", [".py", ".ts", ".tsx", ".js", ".jsx"]
    )
    mappings = topic_map.get("mappings", {})
    all_patterns = [p for patterns in mappings.values() for p in patterns]

    unmapped = []
    for f in changed_files:
        ext = os.path.splitext(f)[1]
        if ext not in extensions:
            continue
        covered = any(fnmatch.fnmatch(f, pat) for pat in all_patterns)
        if not covered:
            unmapped.append(f)
    return sorted(unmapped)


def get_commit_info() -> tuple[str, str]:
    """Get HEAD commit SHA and message."""
    sha = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    message = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return sha, message


def get_changed_files() -> list[str]:
    """Get list of files changed in HEAD commit."""
    result = subprocess.run(
        ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
        capture_output=True, text=True, check=True,
    )
    return [f for f in result.stdout.strip().split("\n") if f]


def write_artifact(project_root: str, artifact: dict) -> str:
    """Write artifact JSON to docs-sync/artifacts/<sha>.json."""
    artifacts_dir = os.path.join(project_root, "docs-sync", "artifacts")
    os.makedirs(artifacts_dir, exist_ok=True)
    path = os.path.join(artifacts_dir, f"{artifact['commit']}.json")
    with open(path, "w") as f:
        json.dump(artifact, f, indent=2)
    return path


def prune_archive(project_root: str, keep: int = 25) -> list[str]:
    """Remove oldest archived artifacts, keeping only the most recent `keep`.

    Returns list of deleted file paths.
    """
    archive_dir = os.path.join(project_root, "docs-sync", "artifacts", "archive")
    if not os.path.isdir(archive_dir):
        return []
    files = sorted(
        Path(archive_dir).glob("*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    deleted = []
    for f in files[keep:]:
        f.unlink()
        deleted.append(str(f))
    return deleted


def write_notification(project_root: str, artifact: dict) -> None:
    """Append a one-line notification to .pending-notification for later consumption.

    Writes nothing for the SILENT case (no affected docs, no unmapped files,
    not skipped).
    """
    sha = artifact["commit"]
    message = artifact["message"]
    skip_reason = artifact.get("skip_reason")
    affected = artifact.get("affected_docs", [])
    unmapped = artifact.get("unmapped_files", [])

    # SILENT case: nothing noteworthy happened
    if not skip_reason and not affected and not unmapped:
        return

    if skip_reason:
        line = f"[docs-sync] {sha} | {message} | Skipped ({skip_reason})"
    elif affected and unmapped:
        names = ", ".join(os.path.basename(d) for d in affected)
        files = ", ".join(unmapped)
        line = f"[docs-sync] {sha} | {message} | Affected: {names} | Unmapped: {files}"
    elif affected:
        names = ", ".join(os.path.basename(d) for d in affected)
        line = f"[docs-sync] {sha} | {message} | Affected: {names}"
    else:
        files = ", ".join(unmapped)
        line = f"[docs-sync] {sha} | {message} | Unmapped: {files}"

    notif_path = os.path.join(project_root, "docs-sync", "artifacts", ".pending-notification")
    os.makedirs(os.path.dirname(notif_path), exist_ok=True)
    with open(notif_path, "a") as f:
        f.write(line + "\n")


def print_summary(artifact: dict, docs_root: str) -> None:
    """Print human-readable summary to stdout."""
    if artifact.get("skip_reason"):
        print(f"[docs-sync] Skipped ({artifact['skip_reason']}).")
        return

    affected = artifact.get("affected_docs", [])
    unmapped = artifact.get("unmapped_files", [])

    if not affected and not unmapped:
        return

    sha = artifact["commit"]
    if affected:
        names = ", ".join(os.path.basename(d) for d in affected)
        print(f"[docs-sync] Commit {sha} may affect documentation:")
        print(f"  Affected: {names}")
        print("  Run /update-docs to sync.")

    if unmapped:
        files = ", ".join(unmapped)
        print(f"[docs-sync] Commit {sha} has unmapped code files:")
        print(f"  Unmapped: {files}")
        print(f"  These files aren't covered by any doc in {docs_root}/.")
        print("  Run /update-docs to review and update the topic map.")


def main() -> None:
    project_root = find_project_root()
    if not project_root:
        return

    topic_map = load_topic_map(project_root)
    if topic_map is None:
        return

    sha, message = get_commit_info()
    docs_root = topic_map.get("config", {}).get("docs_root", "docs/current")

    skip_reason = should_skip_commit(message, topic_map)
    if skip_reason:
        artifact = {
            "commit": sha,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "changed_code_files": [],
            "affected_docs": [],
            "unmapped_files": [],
            "skip_reason": skip_reason,
        }
        write_artifact(project_root, artifact)
        print_summary(artifact, docs_root)
        write_notification(project_root, artifact)
        prune_archive(project_root)
        return

    changed_files = get_changed_files()
    affected_docs = match_files_to_docs(changed_files, topic_map)
    unmapped_files = detect_unmapped_files(changed_files, topic_map)

    # Prepend docs_root to affected doc names for full paths
    affected_full = [f"{docs_root}/{d}" for d in affected_docs]

    artifact = {
        "commit": sha,
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "changed_code_files": changed_files,
        "affected_docs": affected_full,
        "unmapped_files": unmapped_files,
        "skip_reason": None,
    }
    write_artifact(project_root, artifact)
    print_summary(artifact, docs_root)
    write_notification(project_root, artifact)
    prune_archive(project_root)


if __name__ == "__main__":
    main()
