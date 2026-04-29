from __future__ import annotations

from pathlib import Path
from typing import Any


def assert_user_allowed(config: Any, user_id: str | None) -> None:
    if not user_id or user_id not in config.allowed_users:
        raise PermissionError("当前用户不在 allowed_users 白名单中")


def project_config(config: Any, project: str | None) -> tuple[str, Path, str]:
    if not project or project not in config.projects:
        raise PermissionError("项目不在白名单中")
    raw = config.projects[project]
    path = Path(raw["path"]).expanduser().resolve()
    if not path.exists() or not path.is_dir():
        raise FileNotFoundError(f"项目目录不存在：{path}")
    session = raw.get("tmux_session") or f"codex_{project.replace('-', '_')}"
    return project, path, session


def assert_task_safe(config: Any, task: str) -> None:
    lowered = task.lower()
    for pattern in config.forbidden_patterns:
        if pattern.lower() in lowered:
            raise PermissionError(f"任务包含禁止内容：{pattern}")
