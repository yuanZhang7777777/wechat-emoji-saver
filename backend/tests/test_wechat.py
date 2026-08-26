import asyncio

import httpx

from app.wechat import HttpWeChatClient


def test_upload_temp_media_posts_image_multipart(monkeypatch):
    seen = {}

    class FakeAsyncClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url, params, files):
            seen["url"] = url
            seen["params"] = params
            seen["files"] = files
            return httpx.Response(200, json={"media_id": "uploaded-media-1"}, request=httpx.Request("POST", url))

    wx = HttpWeChatClient("appid", "secret")

    async def fake_access_token():
        return "access-token-1"

    wx._get_access_token = fake_access_token
    monkeypatch.setattr("app.wechat.httpx.AsyncClient", FakeAsyncClient)

    media_id = asyncio.run(wx.upload_temp_media(b"image-bytes", "image/jpeg", "emoji.jpg"))

    assert media_id == "uploaded-media-1"
    assert seen["url"] == "https://api.weixin.qq.com/cgi-bin/media/upload"
    assert seen["params"] == {"access_token": "access-token-1", "type": "image"}
    assert seen["files"] == {"media": ("emoji.jpg", b"image-bytes", "image/jpeg")}
