from __future__ import annotations

import asyncio
import shlex
from typing import Any

from security import assert_task_safe, project_config
from session_manager import capture_log, ensure_tmux_session, send_command
from storage import TaskStore


def start_codex_task(config: Any, store: TaskStore, payload: dict[str, Any]) -> dict[str, Any]:
    command = payload["command"]
    user_id: str = payload["user_id"]
    project, cwd, session = project_config(config, command.project)
    assert_task_safe(config, command.task or "")
    task_id = store.create_task(
        project,
        command.task or "",
        user_id,
        payload.get("chat_id"),
        payload.get("message_id"),
    )
    ensure_tmux_session(session, cwd)
    marker = f"codex-task-{task_id}"
    tmux_command = (
        f"cd {shlex.quote(str(cwd))} && "
        f"echo '[{marker}] started' && "
        f"codex {shlex.quote(command.task or '')}; "
        f"echo '[{marker}] finished with exit code '$?; "
        f"git status --short; "
        f"git diff --stat"
    )
    try:
        send_command(session, tmux_command)
    except Exception as exc:
        store.finish_task(task_id, "failed", str(exc))
        raise
    return {
        "reply": f"任务已开始\n项目：{project}\n任务 ID：{task_id}\ntmux：{session}",
        "task_id": task_id,
        "project": project,
        "session": session,
        "marker": marker,
    }


async def watch_task_until_finished(
    store: TaskStore,
    client: Any,
    task_id: int,
    project: str,
    session: str,
    marker: str,
    message_id: str | None,
    chat_id: str | None,
) -> None:
    for _ in range(720):
        await asyncio.sleep(10)
        try:
            summary = await asyncio.to_thread(capture_log, session, 100)
            if f"[{marker}] finished" not in summary:
                continue
            status = "finished"
            if "finished with exit code 0" not in summary:
                status = "failed"
            store.finish_task(task_id, status, summary)
            await client.reply_text(
                message_id,
                chat_id,
                f"任务已结束\n项目：{project}\n状态：{status}\n最近日志：\n{summary[-3000:]}",
            )
            return
        except Exception as exc:
            store.finish_task(task_id, "failed", str(exc))
            await client.reply_text(message_id, chat_id, f"任务监控失败：{exc}")
            return

    try:
        summary = await asyncio.to_thread(capture_log, session, 100)
    except Exception as exc:
        summary = str(exc)
    store.finish_task(task_id, "timeout", summary)
    await client.reply_text(message_id, chat_id, f"任务监控超时\n项目：{project}\n最近日志：\n{summary[-3000:]}")
