from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.yaml"


def ok(message: str) -> None:
    print(f"OK  {message}")


def fail(message: str) -> None:
    print(f"ERR {message}")


def check_python() -> bool:
    if sys.version_info >= (3, 11):
        ok(f"Python {sys.version.split()[0]}")
        return True
    fail("Python >= 3.11 is required")
    return False


def check_dependencies() -> bool:
    modules = ["fastapi", "uvicorn", "yaml", "httpx", "pydantic"]
    missing = [name for name in modules if importlib.util.find_spec(name) is None]
    if missing:
        fail("Missing dependencies: " + ", ".join(missing))
        return False
    ok("Python dependencies installed")
    return True


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        fail("config.yaml not found. Copy config.yaml.example to config.yaml")
        return {}
    try:
        import yaml
    except ImportError:
        fail("PyYAML is not installed; cannot read config.yaml")
        return {}
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    ok("config.yaml exists")
    return data


def check_command(name: str, label: str) -> bool:
    if shutil.which(name):
        ok(f"{label} available: {name}")
        return True
    fail(f"{label} not available: {name}")
    return False


def check_project_paths(config: dict) -> bool:
    projects = config.get("projects") or {}
    if not projects:
        fail("No projects configured")
        return False
    passed = True
    for name, project in projects.items():
        path = Path(str(project.get("path", ""))).expanduser()
        if path.exists() and path.is_dir():
            ok(f"Project path exists: {name} -> {path}")
        else:
            fail(f"Project path missing: {name} -> {path}")
            passed = False
    return passed


def main() -> int:
    checks = [check_python(), check_dependencies()]
    config = load_config()
    codex_command = str((config.get("codex") or {}).get("command", "codex"))
    checks.append(check_command("tmux", "tmux"))
    checks.append(check_command(codex_command, "Codex CLI"))
    if config:
        checks.append(check_project_paths(config))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
