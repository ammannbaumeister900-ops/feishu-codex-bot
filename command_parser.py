from __future__ import annotations

from pydantic import BaseModel


class Command(BaseModel):
    name: str
    project: str | None = None
    task: str | None = None


def parse_command(text: str) -> Command:
    text = text.strip()
    if text == "/help":
        return Command(name="help")
    if text == "/projects":
        return Command(name="projects")
    if text == "/status":
        return Command(name="status")
    if text.startswith("/log "):
        project = text.split(maxsplit=1)[1].strip()
        return Command(name="log", project=project)
    if text.startswith("/run "):
        parts = text.split(maxsplit=2)
        if len(parts) < 3:
            raise ValueError("Usage: /run <project> <task>")
        return Command(name="run", project=parts[1], task=parts[2])
    raise ValueError("Unknown command. Send /help for available commands.")


def help_text() -> str:
    return (
        "Available commands:\n"
        "/help\n"
        "/projects\n"
        "/run <project> <task>\n"
        "/status\n"
        "/log <project>"
    )
