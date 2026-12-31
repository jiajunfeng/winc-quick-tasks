#!/usr/bin/env python3
"""Quick Tasks runner for Winc backed by .winc/run.json."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path


def get_mru_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".cache")))
        return base / "winc-quick-tasks" / "mru.json"
    base = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache")))
    return base / "winc-quick-tasks-mru.json"


MRU_PATH = get_mru_path()


def strip_jsonc(text: str) -> str:
    """Strip // comments, /* */ comments, and trailing commas from JSONC."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out = []
    for line in text.splitlines():
        in_str = False
        esc = False
        res = []
        i = 0
        while i < len(line):
            ch = line[i]
            if in_str:
                res.append(ch)
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                    res.append(ch)
                elif ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                    break
                else:
                    res.append(ch)
            i += 1
        out.append("".join(res))
    cleaned = "\n".join(out)
    cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
    return cleaned


def load_tasks(root: Path) -> list[dict]:
    run_json = root / ".winc" / "run.json"
    if not run_json.is_file():
        return []
    data = json.loads(strip_jsonc(run_json.read_text(encoding="utf-8")))
    configs = data.get("configurations", [])
    return [c for c in configs if isinstance(c, dict) and c.get("name")]


def load_mru(root_key: str) -> list[str]:
    try:
        if MRU_PATH.is_file():
            data = json.loads(MRU_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return list(data.get(root_key, []))
    except Exception:
        pass
    return []


def save_mru(root_key: str, task_name: str) -> None:
    try:
        MRU_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = {}
        if MRU_PATH.is_file():
            loaded = json.loads(MRU_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        mru = [x for x in data.get(root_key, []) if x != task_name]
        mru.insert(0, task_name)
        data[root_key] = mru[:50]
        MRU_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def format_detail(task: dict, is_recent: bool) -> str:
    parts = []
    if is_recent:
        parts.append("Recent")
    deps = task.get("dependsOn")
    if deps:
        if isinstance(deps, str):
            deps = [deps]
        parts.append("depends on " + ", ".join(str(d) for d in deps))
    cmd = task.get("command", "")
    args = task.get("args", [])
    if cmd:
        summary = " ".join([str(cmd)] + [str(a) for a in args])
        parts.append(summary)
    return " · ".join(parts).replace("\t", " ").replace("\n", " ")


def cmd_list(root: Path) -> int:
    tasks = load_tasks(root)
    if not tasks:
        return 0
    mru = load_mru(str(root))
    mru_rank = {name: idx for idx, name in enumerate(mru)}
    indexed = list(enumerate(tasks))
    indexed.sort(
        key=lambda pair: (0, mru_rank[pair[1]["name"]])
        if pair[1]["name"] in mru_rank
        else (1, pair[0])
    )
    for _, task in indexed:
        name = task["name"]
        detail = format_detail(task, name in mru_rank)
        print(f"{name}\t{name}\t{detail}")
    return 0


def resolve_plan(
    task_name: str,
    by_name: dict[str, dict],
    visiting: set[str],
    visited: set[str],
    plan: list[dict],
) -> None:
    if task_name in visited:
        return
    if task_name in visiting:
        raise RuntimeError(f"Circular dependsOn detected: {task_name}")
    task = by_name.get(task_name)
    if not task:
        raise RuntimeError(f"Task not found in .winc/run.json: {task_name}")
    visiting.add(task_name)
    deps = task.get("dependsOn", [])
    if isinstance(deps, str):
        deps = [deps]
    for dep in deps:
        resolve_plan(str(dep), by_name, visiting, visited, plan)
    visiting.remove(task_name)
    visited.add(task_name)
    plan.append(task)


def cmd_run(root: Path, task_name: str) -> int:
    tasks = load_tasks(root)
    by_name = {t["name"]: t for t in tasks}
    if task_name not in by_name:
        print(f"[quick-tasks] Task not found in .winc/run.json: {task_name}", file=sys.stderr)
        return 1

    save_mru(str(root), task_name)
    plan: list[dict] = []
    try:
        resolve_plan(task_name, by_name, set(), set(), plan)
    except RuntimeError as exc:
        print(f"[quick-tasks] {exc}", file=sys.stderr)
        return 1

    for step in plan:
        step_name = step["name"]
        cmd = step.get("command")
        if not cmd:
            continue
        args = [str(a) for a in step.get("args", [])]
        cwd = root / step.get("cwd", ".")
        env = os.environ.copy()
        for k, v in (step.get("env") or {}).items():
            env[str(k)] = str(v)

        print(f"\033[36m==> [{step_name}]\033[0m", flush=True)
        if args:
            proc = subprocess.run([str(cmd)] + args, cwd=str(cwd), env=env)
        else:
            proc = subprocess.run(str(cmd), cwd=str(cwd), env=env, shell=True)
        if proc.returncode != 0:
            print(
                f"\033[31m==> [{step_name}] exited with code {proc.returncode}\033[0m",
                file=sys.stderr,
                flush=True,
            )
            return proc.returncode
    return 0


def select_build_task(tasks: list[dict]) -> dict:
    for task in tasks:
        if task.get("isDefault") is True:
            return task
        group = task.get("group")
        if isinstance(group, dict) and group.get("kind") == "build" and group.get("isDefault"):
            return task
    for task in tasks:
        group = task.get("group")
        if group == "build" or (isinstance(group, dict) and group.get("kind") == "build"):
            return task
    for task in tasks:
        if "build" in task.get("name", "").lower():
            return task
    return tasks[0]


def cmd_build(root: Path) -> int:
    tasks = load_tasks(root)
    if not tasks:
        print("[quick-tasks] No tasks found in .winc/run.json", file=sys.stderr)
        return 1
    target = select_build_task(tasks)
    return cmd_run(root, target["name"])


def main() -> int:
    root = Path.cwd()
    if len(sys.argv) < 2:
        print("Usage: tasks.py <list|run|build> [task_name]", file=sys.stderr)
        return 2
    action = sys.argv[1]
    if action == "list":
        return cmd_list(root)
    if action == "build":
        return cmd_build(root)
    if action == "run" and len(sys.argv) >= 3:
        return cmd_run(root, sys.argv[2])
    print("Usage: tasks.py <list|run|build> [task_name]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
