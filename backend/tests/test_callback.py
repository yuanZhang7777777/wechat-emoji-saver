import hashlib

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


class FakeWeChatClient:
    async def download_temp_media(self, media_id: str) -> tuple[bytes, str | None]:
        assert media_id == "media-1"
        return b"\x89PNG\r\nimage-data", "image/png"

    async def code_to_openid(self, code: str) -> str:
        assert code == "login-code"
        return "openid-1"


def signed_query(token: str, timestamp: str = "1723210000", nonce: str = "nonce-123") -> dict[str, str]:
    raw = "".join(sorted([token, timestamp, nonce]))
    return {
        "signature": hashlib.sha1(raw.encode("utf-8")).hexdigest(),
        "timestamp": timestamp,
        "nonce": nonce,
    }


def test_wechat_get_callback_echoes_challenge(tmp_path):
    settings = Settings(
        wechat_token="local-token",
        wechat_appid="appid",
        wechat_secret="secret",
        public_base_url="http://39.105.20.169",
        upload_dir=tmp_path,
    )
    client = TestClient(create_app(settings=settings, wechat_client=FakeWeChatClient()))

    response = client.get("/wechat/callback", params={**signed_query("local-token"), "echostr": "ok"})

    assert response.status_code == 200
    assert response.text == "ok"


def test_image_callback_saves_latest_result_for_user(tmp_path):
    settings = Settings(
        wechat_token="local-token",
        wechat_appid="appid",
        wechat_secret="secret",
        public_base_url="http://39.105.20.169",
        upload_dir=tmp_path,
    )
    client = TestClient(create_app(settings=settings, wechat_client=FakeWeChatClient()))
    xml = b"""
    <xml>
      <ToUserName><![CDATA[appid]]></ToUserName>
      <FromUserName><![CDATA[openid-1]]></FromUserName>
      <CreateTime>1723210000</CreateTime>
      <MsgType><![CDATA[image]]></MsgType>
      <PicUrl><![CDATA[https://example.test/image.png]]></PicUrl>
      <MediaId><![CDATA[media-1]]></MediaId>
      <MsgId>1</MsgId>
    </xml>
    """

    response = client.post(
        "/wechat/callback",
        params=signed_query("local-token"),
        content=xml,
        headers={"content-type": "application/xml"},
    )
    latest = client.post("/api/session/login", json={"code": "login-code"}).json()["latest"]

    assert response.status_code == 200
    assert response.text == "success"
    assert latest["openid"] == "openid-1"
    assert latest["url"].startswith("http://39.105.20.169/files/")


def test_public_files_route_does_not_expose_metadata_index(tmp_path):
    settings = Settings(
        wechat_token="local-token",
        wechat_appid="appid",
        wechat_secret="secret",
        public_base_url="http://39.105.20.169",
        upload_dir=tmp_path,
    )
    client = TestClient(create_app(settings=settings, wechat_client=FakeWeChatClient()))
    xml = b"""
    <xml>
      <FromUserName><![CDATA[openid-1]]></FromUserName>
      <MsgType><![CDATA[image]]></MsgType>
      <MediaId><![CDATA[media-1]]></MediaId>
    </xml>
    """

    client.post(
        "/wechat/callback",
        params=signed_query("local-token"),
        content=xml,
        headers={"content-type": "application/xml"},
    )

    response = client.get("/files/index.json")

    assert response.status_code == 404
