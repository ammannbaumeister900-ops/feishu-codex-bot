from __future__ import annotations

import subprocess
from pathlib import Path


def run_checked(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=30, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Command not found: {args[0]}") from exc


def ensure_tmux_session(session: str, cwd: Path) -> None:
    has_session = run_checked(["tmux", "has-session", "-t", session])
    if has_session.returncode != 0:
        created = run_checked(["tmux", "new-session", "-d", "-s", session, "-c", str(cwd)])
        if created.returncode != 0:
            raise RuntimeError(created.stderr.strip() or "tmux session create failed")


def capture_log(session: str, lines: int = 100) -> str:
    result = run_checked(["tmux", "capture-pane", "-pt", session, "-S", f"-{lines}"])
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "tmux log capture failed")
    return result.stdout.strip()


def send_command(session: str, command: str) -> None:
    sent = run_checked(["tmux", "send-keys", "-t", session, command, "Enter"])
    if sent.returncode != 0:
        raise RuntimeError(sent.stderr.strip() or "failed to send command to tmux")
