from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from command_parser import help_text, parse_command
from feishu_client import FeishuClient
from runner import start_codex_task, watch_task_until_finished
from security import assert_user_allowed, project_config
from session_manager import capture_log
from storage import TaskStore


CONFIG_PATH = os.getenv("CONFIG_PATH", "config.yaml")


class AppConfig(BaseModel):
    data: dict[str, Any]

    @classmethod
    def load(cls) -> "AppConfig":
        path = Path(CONFIG_PATH)
        if not path.exists():
            raise RuntimeError(f"Config file not found: {path}. Copy config.yaml.example to config.yaml first.")
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        config = cls(data=data)
        missing = []
        if not config.app_id:
            missing.append("feishu.app_id")
        if not config.app_secret:
            missing.append("feishu.app_secret")
        if missing:
            raise RuntimeError(f"Missing required config values: {', '.join(missing)}")
        return config

    @property
    def verification_token(self) -> str:
        return str(self.data.get("feishu", {}).get("verification_token", ""))

    @property
    def allowed_users(self) -> set[str]:
        return set(self.data.get("allowed_users") or self.data.get("security", {}).get("allowed_users", []))

    @property
    def blocked_patterns(self) -> list[str]:
        defaults = ["rm -rf", "sudo", ".env", "id_rsa", "secret", "private_key"]
        security = self.data.get("security", {})
        return list(security.get("blocked_patterns") or security.get("forbidden_patterns") or defaults)

    @property
    def forbidden_patterns(self) -> list[str]:
        return self.blocked_patterns

    @property
    def projects(self) -> dict[str, dict[str, str]]:
        return dict(self.data.get("projects", {}))

    @property
    def sqlite_path(self) -> str:
        return str(self.data.get("storage", {}).get("sqlite_path", "./data/tasks.sqlite3"))

    @property
    def app_id(self) -> str:
        return str(self.data.get("feishu", {}).get("app_id", ""))

    @property
    def app_secret(self) -> str:
        return str(self.data.get("feishu", {}).get("app_secret", ""))

    @property
    def codex_command(self) -> str:
        return str(self.data.get("codex", {}).get("command", "codex"))

    @property
    def codex_model(self) -> str:
        return str(self.data.get("codex", {}).get("model", ""))

    @property
    def codex_timeout_seconds(self) -> int:
        return int(self.data.get("codex", {}).get("timeout_seconds", 7200))


def extract_text_message(body: dict[str, Any]) -> dict[str, Any] | None:
    event = body.get("event", {})
    message = event.get("message", {})
    if message.get("message_type") != "text":
        return None
    try:
        content = json.loads(message.get("content") or "{}")
    except json.JSONDecodeError:
        return None
    return {
        "text": content.get("text", ""),
        "user_id": event.get("sender", {}).get("sender_id", {}).get("open_id"),
        "chat_id": message.get("chat_id"),
        "message_id": message.get("message_id"),
    }


async def safe_reply_text(message_id: str | None, chat_id: str | None, text: str) -> None:
    try:
        await feishu.reply_text(message_id, chat_id, text)
    except Exception:
        return


app = FastAPI(title="Feishu Codex Bot")
config = AppConfig.load()
store = TaskStore(config.sqlite_path)
feishu = FeishuClient(config)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/feishu/events")
async def feishu_events(request: Request, background_tasks: BackgroundTasks):
    body = await request.json()
    if body.get("type") == "url_verification":
        if body.get("token") != config.verification_token:
            raise HTTPException(status_code=403, detail="invalid verification token")
        return JSONResponse({"challenge": body.get("challenge")})

    if body.get("token") and body.get("token") != config.verification_token:
        raise HTTPException(status_code=403, detail="invalid verification token")

    msg = extract_text_message(body)
    if not msg:
        return {"code": 0, "msg": "ignored"}

    watch_args: tuple[Any, ...] | None = None
    try:
        assert_user_allowed(config, msg["user_id"])
        command = parse_command(msg["text"])
        if command.name == "help":
            reply = help_text()
        elif command.name == "projects":
            reply = "Available projects:\n" + "\n".join(f"- {name}" for name in config.projects)
        elif command.name == "status":
            tasks = store.list_recent(10)
            reply = "Recent tasks:\n" + "\n".join(
                f"#{t['id']} {t['project']} {t['status']} {t['task'][:80]}" for t in tasks
            )
        elif command.name == "log":
            project, _cwd, session = project_config(config, command.project)
            reply = f"{project} recent log:\n{capture_log(session, 100)[-3500:]}"
        elif command.name == "run":
            started = start_codex_task(
                config,
                store,
                {
                    "command": command,
                    "user_id": msg["user_id"],
                    "chat_id": msg["chat_id"],
                    "message_id": msg["message_id"],
                },
            )
            reply = started["reply"]
            watch_args = (
                store,
                feishu,
                started["task_id"],
                started["project"],
                started["session"],
                started["marker"],
                msg["message_id"],
                msg["chat_id"],
            )
        else:
            reply = "Unknown command. Send /help for available commands."
    except PermissionError as exc:
        reply = str(exc)
    except FileNotFoundError as exc:
        reply = str(exc)
    except Exception as exc:
        reply = f"Command failed: {exc}"

    background_tasks.add_task(safe_reply_text, msg["message_id"], msg["chat_id"], reply)
    if watch_args:
        background_tasks.add_task(watch_task_until_finished, *watch_args)
    return {"code": 0}
