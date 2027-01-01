#!/usr/bin/env python3
"""Enforce no TODOs across Antigravity PreToolUse and Claude Code PostToolUse."""

from __future__ import annotations

import json
import os
import pathlib
import re
import sys

SOURCE = {".py", ".ts", ".svelte", ".html", ".css", ".js"}
MARKER = re.compile(r"\b(TODO|FIXME|XXX)\b")
EXCLUDED_DIRS = {".claude", ".agents"}


def _repo_root(payload: dict[str, object] | None = None) -> pathlib.Path:
    if env_dir := os.environ.get("CLAUDE_PROJECT_DIR"):
        return pathlib.Path(env_dir).resolve()
    if payload:
        if isinstance(cwd := payload.get("cwd"), str) and cwd:
            return pathlib.Path(cwd).resolve()
        workspaces = payload.get("workspacePaths")
        if isinstance(workspaces, list) and workspaces and isinstance(workspaces[0], str):
            return pathlib.Path(workspaces[0]).resolve()
    return pathlib.Path(__file__).resolve().parents[2]


def _is_guarded(path: pathlib.Path, root: pathlib.Path) -> bool:
    if path.suffix not in SOURCE:
        return False
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        return False
    return not any(part in EXCLUDED_DIRS for part in resolved.relative_to(root).parts)


def _find_hits(label: str, text: str) -> list[str]:
    return [f"{label}:{n}" for n, line in enumerate(text.splitlines(), 1) if MARKER.search(line)]


def _prospective_text(tool_name: str, args: dict[str, object], path: pathlib.Path) -> str | None:
    if tool_name == "write_file":
        content = args.get("Content")
        if not isinstance(content, str):
            return None
        if args.get("Append") and path.is_file():
            return path.read_text(encoding="utf-8") + content
        return content
    if tool_name == "edit_file":
        if not path.is_file():
            return None
        current = path.read_text(encoding="utf-8")
        edits = args.get("Edits")
        if isinstance(edits, list):
            for item in edits:
                if isinstance(item, dict):
                    t, r = item.get("Target"), item.get("Replacement")
                    if isinstance(t, str) and isinstance(r, str) and t in current:
                        current = current.replace(t, r)
            return current
        target, replacement = args.get("Target"), args.get("Replacement")
        if isinstance(target, str) and isinstance(replacement, str):
            return current.replace(target, replacement) if target in current else current
    return None


def _run_antigravity(payload: dict[str, object]) -> int:
    root = _repo_root(payload)
    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        print(json.dumps({"decision": "allow"}))
        return 0
    tool_name, args = tool_call.get("name"), tool_call.get("args")
    if not isinstance(tool_name, str) or not isinstance(args, dict):
        print(json.dumps({"decision": "allow"}))
        return 0
    raw_path = args.get("Path")
    if not isinstance(raw_path, str) or not raw_path:
        print(json.dumps({"decision": "allow"}))
        return 0
    path = pathlib.Path(raw_path)
    if not path.is_absolute():
        path = root / path
    if not _is_guarded(path, root):
        print(json.dumps({"decision": "allow"}))
        return 0
    text = _prospective_text(tool_name, args, path)
    if text is None:
        print(json.dumps({"decision": "allow"}))
        return 0
    hits = _find_hits(str(path.resolve().relative_to(root)), text)
    if hits:
        reason = (
            "No TODOs (docs/principles.md#code): do the work now, or run it through /intake onto "
            "BOARD.md. Remove: " + ", ".join(hits[:5])
        )
        print(json.dumps({"decision": "deny", "reason": reason}))
        return 0
    print(json.dumps({"decision": "allow"}))
    return 0


def _run_claude(payload: dict[str, object]) -> int:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    raw_path = tool_input.get("file_path")
    if not isinstance(raw_path, str) or not raw_path:
        return 0
    root = _repo_root(payload)
    path = pathlib.Path(raw_path)
    if not path.is_absolute():
        path = root / path
    if not path.is_file() or not _is_guarded(path, root):
        return 0
    hits = _find_hits(str(path.resolve().relative_to(root)), path.read_text(encoding="utf-8"))
    if hits:
        print(
            "No TODOs (docs/principles.md#code): do the work now, or run it through /intake onto "
            "BOARD.md. Remove: " + ", ".join(hits[:5]),
            file=sys.stderr,
        )
        return 2
    return 0


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except ValueError:
        return 0
    if not isinstance(payload, dict):
        return 0
    if payload.get("hookEventName") == "PreToolUse":
        return _run_antigravity(payload)
    if "tool_input" in payload:
        return _run_claude(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
