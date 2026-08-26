from __future__ import annotations

import time
from typing import Protocol

import httpx


class WeChatClient(Protocol):
    async def download_temp_media(self, media_id: str) -> tuple[bytes, str | None]:
        ...

    async def upload_temp_media(self, content: bytes, content_type: str | None, filename: str) -> str:
        ...

    async def code_to_openid(self, code: str) -> str:
        ...


class HttpWeChatClient:
    def __init__(self, appid: str, secret: str) -> None:
        self.appid = appid
        self.secret = secret
        self._access_token: str | None = None
        self._access_token_expires_at = 0.0

    async def download_temp_media(self, media_id: str) -> tuple[bytes, str | None]:
        access_token = await self._get_access_token()
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                "https://api.weixin.qq.com/cgi-bin/media/get",
                params={"access_token": access_token, "media_id": media_id},
            )
        response.raise_for_status()
        content_type = response.headers.get("content-type")
        if content_type and "application/json" in content_type:
            raise RuntimeError(response.text)
        return response.content, content_type

    async def upload_temp_media(self, content: bytes, content_type: str | None, filename: str) -> str:
        access_token = await self._get_access_token()
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                "https://api.weixin.qq.com/cgi-bin/media/upload",
                params={"access_token": access_token, "type": "image"},
                files={"media": (filename, content, content_type or "application/octet-stream")},
            )
        response.raise_for_status()
        data = response.json()
        if "media_id" not in data:
            raise RuntimeError(f"WeChat media upload failed: {data}")
        return data["media_id"]

    async def code_to_openid(self, code: str) -> str:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "https://api.weixin.qq.com/sns/jscode2session",
                params={
                    "appid": self.appid,
                    "secret": self.secret,
                    "js_code": code,
                    "grant_type": "authorization_code",
                },
            )
        response.raise_for_status()
        data = response.json()
        if "openid" not in data:
            raise RuntimeError(f"WeChat code2session failed: {data}")
        return data["openid"]

    async def _get_access_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._access_token_expires_at:
            return self._access_token

        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "https://api.weixin.qq.com/cgi-bin/token",
                params={
                    "grant_type": "client_credential",
                    "appid": self.appid,
                    "secret": self.secret,
                },
            )
        response.raise_for_status()
        data = response.json()
        if "access_token" not in data:
            raise RuntimeError(f"WeChat access token failed: {data}")
        self._access_token = data["access_token"]
        self._access_token_expires_at = now + int(data.get("expires_in", 7200)) - 300
        return self._access_token
