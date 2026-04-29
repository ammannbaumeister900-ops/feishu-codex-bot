# feishu-codex-bot

飞书版 Codex 远程控制台 MVP。服务接收飞书机器人文本消息，解析 `/run` 等命令，在配置白名单项目目录中通过 `tmux` 调用 Codex CLI，并把结果回传飞书。

## 功能

- `POST /feishu/events`：飞书事件订阅入口
- URL verification challenge 校验
- 普通文本消息处理
- `allowed_users` 用户白名单
- `projects` 项目目录白名单
- 命令：`/help`、`/projects`、`/run <project> <task>`、`/status`、`/log <project>`
- SQLite 记录任务状态
- tmux 创建或复用会话

## 本地启动

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp config.yaml.example config.yaml
uvicorn app:app --host 0.0.0.0 --port 8000
```

运行环境需要已安装：

- `tmux`
- `git`
- `codex` CLI

## 飞书自建应用配置

1. 在飞书开放平台创建自建应用。
2. 开启「机器人」能力。
3. 在「事件订阅」中配置请求地址：`https://你的域名/feishu/events`。
4. 保存事件订阅时，飞书会发送 URL verification，服务会校验 `verification_token` 并返回 `challenge`。
5. 订阅事件：接收消息事件。
6. 发布应用，并把机器人加入目标会话。
7. 把允许使用机器人的用户 `open_id` 写入 `config.yaml` 的 `security.allowed_users`。

## config.yaml 示例

```yaml
server:
  host: 0.0.0.0
  port: 8000
  public_base_url: https://bot.example.com

feishu:
  app_id: cli_xxxxxxxxxxxxx
  app_secret: your_app_secret
  verification_token: your_event_verification_token
  encrypt_key: ""

security:
  allowed_users:
    - ou_xxxxxxxxxxxxx
  forbidden_patterns:
    - "rm -rf"
    - "sudo"
    - ".env"
    - "id_rsa"
    - "secret"
    - "private_key"

projects:
  theme-heat:
    path: /srv/projects/theme-heat-main
    tmux_session: codex_theme_heat

storage:
  sqlite_path: ./data/tasks.sqlite3
```

## 使用命令

```text
/help
/projects
/run theme-heat 修复后端启动报错
/status
/log theme-heat
```

## systemd 部署示例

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

## nginx 反向代理示例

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

## 安全边界

本 MVP 只允许操作 `config.yaml` 中声明的项目目录，并在任务文本中拦截 `rm -rf`、`sudo`、`.env`、密钥文件关键词。生产部署时建议把服务运行在低权限用户下，并把白名单项目目录权限收紧到必要范围。

## 代码结构

- `app.py`：FastAPI 应用、事件入口、配置加载
- `feishu_client.py`：飞书 access token 获取与消息回复
- `command_parser.py`：命令解析和帮助文案
- `runner.py`：Codex 任务启动与后台监控
- `session_manager.py`：tmux 会话、命令发送、日志读取
- `security.py`：用户、项目、任务文本安全校验
- `storage.py`：SQLite 任务记录
