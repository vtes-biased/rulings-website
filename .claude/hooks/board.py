#!/usr/bin/env python3
"""SessionStart hook: inject BOARD.md into Claude Code and Antigravity."""

from __future__ import annotations

import json
import os
import pathlib
import sys


def _repo_root(payload: dict[str, object]) -> pathlib.Path:
    if env_dir := os.environ.get("CLAUDE_PROJECT_DIR"):
        return pathlib.Path(env_dir).resolve()
    if isinstance(cwd := payload.get("cwd"), str) and cwd:
        return pathlib.Path(cwd).resolve()
    workspaces = payload.get("workspacePaths")
    if isinstance(workspaces, list) and workspaces and isinstance(workspaces[0], str):
        return pathlib.Path(workspaces[0]).resolve()
    return pathlib.Path(__file__).resolve().parents[2]


def _load_payload() -> dict[str, object]:
    raw = sys.stdin.read().strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def main() -> None:
    payload = _load_payload()
    board_path = _repo_root(payload) / "BOARD.md"
    if not board_path.is_file():
        return
    lines = board_path.read_text(encoding="utf-8").splitlines()
    try:
        sep = lines.index("---")
    except ValueError:
        body = "\n".join(lines).strip()
    else:
        body = "\n".join(lines[sep + 1 :]).strip()
    text = (
        f"## The board right now\n\n{body}\n\n"
        "Read docs/index.md before changing anything. /intake to add a line, /ship to take the top one.\n"
    )
    if "hookEventName" in payload:
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": text}}]}))
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
