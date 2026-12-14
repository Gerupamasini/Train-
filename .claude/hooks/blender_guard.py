#!/usr/bin/env python3
"""PreToolUse guard for the Blender rules in CLAUDE.md.

Blocks the old code-built model pipeline under blender/:
- Write / Edit / MultiEdit / NotebookEdit on any file under blender/
- Bash commands that run a script under blender/ (python ... blender/..., blender ... --python blender/...)
- Bash commands that write into blender/ (redirect, tee, sed -i)
"""
import json
import os
import re
import sys

REASON = (
    "CLAUDE.md の絶対ルールにより、blender/ のスクリプトでモデルを作る従来の方式は禁止です。"
    "3D モデルは sculpting スキルを使い、Blender MCP 経由のスカルプトで作ってください。"
    "（最初に blender-director スキル。MCP がつながっていなければ、作らずにユーザーに接続を頼む）"
)

RUN_SCRIPT = re.compile(
    r"(?:^|[\s;&|(])(?:python[0-9.]*|py|blender(?:\.exe)?)(?=\s)[^;&|\n]*?"
    r"(?:^|[\s\"'=])(?:\./)?blender/"
)
WRITE_INTO = re.compile(
    r"(?:>>?\s*|\btee\s+(?:-a\s+)?|\bsed\s+-i\S*\s+(?:[^;&|\n]*\s)?)[\"']?(?:\./)?blender/"
)


def deny():
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": REASON,
            }
        },
        sys.stdout,
        ensure_ascii=False,
    )
    sys.exit(0)


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    project = os.path.realpath(
        os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    )
    guarded = os.path.join(project, "blender")

    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        if path:
            if not os.path.isabs(path):
                path = os.path.join(data.get("cwd") or project, path)
            path = os.path.realpath(path)
            if path == guarded or path.startswith(guarded + os.sep):
                deny()
    elif tool == "Bash":
        cmd = ti.get("command") or ""
        if RUN_SCRIPT.search(cmd) or WRITE_INTO.search(cmd):
            deny()


if __name__ == "__main__":
    main()
