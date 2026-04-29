from __future__ import annotations

import json
import time
from typing import Any

import httpx


class FeishuClient:
    def __init__(self, config: Any) -> None:
        self.config = config
        self._token: str | None = None
        self._token_expires_at = 0.0

    async def tenant_access_token(self) -> str:
        if self._token and time.time() < self._token_expires_at:
            return self._token
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                json={"app_id": self.config.app_id, "app_secret": self.config.app_secret},
            )
            resp.raise_for_status()
            payload = resp.json()
        if payload.get("code") != 0:
            raise RuntimeError(f"failed to get Feishu token: {payload}")
        self._token = payload["tenant_access_token"]
        self._token_expires_at = time.time() + int(payload.get("expire", 7200)) - 120
        return self._token

    async def reply_text(self, message_id: str | None, chat_id: str | None, text: str) -> None:
        if not message_id and not chat_id:
            return
        token = await self.tenant_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(timeout=10) as client:
            if message_id:
                await client.post(
                    f"https://open.feishu.cn/open-apis/im/v1/messages/{message_id}/reply",
                    headers=headers,
                    json={"content": json.dumps({"text": text}, ensure_ascii=False), "msg_type": "text"},
                )
                return
            await client.post(
                "https://open.feishu.cn/open-apis/im/v1/messages",
                params={"receive_id_type": "chat_id"},
                headers=headers,
                json={
                    "receive_id": chat_id,
                    "content": json.dumps({"text": text}, ensure_ascii=False),
                    "msg_type": "text",
                },
            )
