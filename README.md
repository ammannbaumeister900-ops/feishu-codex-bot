# feishu-codex-bot

Feishu Codex Bot is a small MVP service that receives Feishu bot messages, parses commands, and starts Codex CLI tasks inside whitelisted project directories through `tmux`.

The bot is intended for controlled development and integration use. It does not automatically commit or push code.

## Project Structure

- `app.py`: FastAPI app, event endpoint, config loading, command dispatch.
- `feishu_client.py`: Feishu access token and text replies.
- `command_parser.py`: Bot command parsing and help text.
- `runner.py`: Codex task startup and task watcher.
- `session_manager.py`: `tmux` session, command, and log helpers.
- `security.py`: user, project, and task text checks.
- `storage.py`: SQLite task records.
- `config.yaml.example`: safe example configuration.
- `scripts/check_env.py`: local environment readiness check.

## Install

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Create `config.yaml`

```bash
cp config.yaml.example config.yaml
```

Then edit `config.yaml` and set:

- `feishu.app_id`
- `feishu.app_secret`
- `feishu.verification_token`
- `allowed_users`
- `projects.<name>.path`

Do not commit `config.yaml`.

## Local Start

```bash
python scripts/check_env.py
uvicorn app:app --host 0.0.0.0 --port 8000
```

You can also set a custom config path:

```bash
CONFIG_PATH=/srv/feishu-codex-bot/config.yaml uvicorn app:app --host 0.0.0.0 --port 8000
```

## Windows Notes

Windows does not include `tmux` by default. For realistic integration testing, deploy to a Linux server or run the service through WSL2 with `tmux`, `git`, and the Codex CLI installed.

## Feishu App Setup

1. Create a Feishu self-built app.
2. Enable bot capability.
3. Configure the event subscription URL, for example `https://bot.example.com/feishu/events`.
4. Save the event subscription and complete URL verification. The service checks `verification_token` and returns the `challenge`.
5. Subscribe to message receive events.
6. Publish the app and add the bot to the target chat.
7. Add allowed user `open_id` values to `allowed_users` in `config.yaml`.

## Commands

```text
/help
/projects
/run <project> <task>
/status
/log <project>
```

Example:

```text
/run theme-heat fix the backend startup error
```

## Security

- `allowed_users` limits who can use the bot.
- `projects` is a whitelist. Tasks can only run in configured project paths.
- `security.blocked_patterns` blocks dangerous task text before execution.
- The bot does not automatically commit or push code.
- Keep `feishu.app_secret`, tokens, `.env`, and `config.yaml` out of Git.

## Deploy With systemd

```ini
[Unit]
Description=Feishu Codex Bot
After=network.target

[Service]
WorkingDirectory=/srv/feishu-codex-bot
Environment=CONFIG_PATH=/srv/feishu-codex-bot/config.yaml
ExecStart=/srv/feishu-codex-bot/.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3
User=codex

[Install]
WantedBy=multi-user.target
```

## nginx Reverse Proxy

```nginx
server {
    listen 443 ssl;
    server_name bot.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```
