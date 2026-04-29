from __future__ import annotations

from pathlib import Path
from typing import Any


def assert_user_allowed(config: Any, user_id: str | None) -> None:
    if not user_id or user_id not in config.allowed_users:
        raise PermissionError("Access denied.")


def project_config(config: Any, project: str | None) -> tuple[str, Path, str]:
    if not project or project not in config.projects:
        raise PermissionError(f"Project is not allowed: {project or '(empty)'}")
    raw = config.projects[project]
    path = Path(raw["path"]).expanduser().resolve()
    if not path.exists() or not path.is_dir():
        raise FileNotFoundError(f"Project path does not exist: {path}")
    session = raw.get("tmux_session") or f"codex_{project.replace('-', '_')}"
    return project, path, session


def assert_task_safe(config: Any, task: str) -> None:
    lowered = task.lower()
    for pattern in config.blocked_patterns:
        if pattern.lower() in lowered:
            raise PermissionError(f"Task contains blocked content: {pattern}")
