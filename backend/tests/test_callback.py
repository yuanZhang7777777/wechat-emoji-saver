import base64
import hashlib
import logging
import struct
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from app.config import Settings
from app.main import create_app
from app.security import verify_wechat_message_signature
from app.wechat_crypto import decrypt_wechat_xml


class FakeWeChatClient:
    def __init__(self) -> None:
        self.uploaded_media: list[tuple[bytes, str | None, str]] = []

    async def download_temp_media(self, media_id: str) -> tuple[bytes, str | None]:
        assert media_id == "media-1"
        return b"\x89PNG\r\nimage-data", "image/png"

    async def upload_temp_media(self, content: bytes, content_type: str | None, filename: str) -> str:
        self.uploaded_media.append((content, content_type, filename))
        return "reply-media-1"

    async def code_to_openid(self, code: str) -> str:
        assert code == "login-code"
        return "openid-1"


class FailingUploadWeChatClient(FakeWeChatClient):
    async def upload_temp_media(self, content: bytes, content_type: str | None, filename: str) -> str:
        self.uploaded_media.append((content, content_type, filename))
        raise RuntimeError("upload failed")


def signed_query(token: str, timestamp: str = "1723210000", nonce: str = "nonce-123") -> dict[str, str]:
    raw = "".join(sorted([token, timestamp, nonce]))
    return {
        "signature": hashlib.sha1(raw.encode("utf-8")).hexdigest(),
        "timestamp": timestamp,
        "nonce": nonce,
    }


def signed_encrypted_query(
    token: str,
    encrypted: str,
    timestamp: str = "1723210000",
    nonce: str = "nonce-123",
) -> dict[str, str]:
    raw = "".join(sorted([token, timestamp, nonce, encrypted]))
    return {
        "signature": hashlib.sha1("".join(sorted([token, timestamp, nonce])).encode("utf-8")).hexdigest(),
        "msg_signature": hashlib.sha1(raw.encode("utf-8")).hexdigest(),
        "timestamp": timestamp,
        "nonce": nonce,
        "encrypt_type": "aes",
    }


def encrypted_xml(plain_xml: bytes, appid: str, encoding_aes_key: str) -> str:
    key = base64.b64decode(encoding_aes_key + "=")
    content = b"0" * 16 + struct.pack("!I", len(plain_xml)) + plain_xml + appid.encode("utf-8")
    pad_len = 32 - (len(content) % 32)
    padded = content + bytes([pad_len]) * pad_len
    encryptor = Cipher(algorithms.AES(key), modes.CBC(key[:16])).encryptor()
    ciphertext = encryptor.update(padded) + encryptor.finalize()
    encrypted = base64.b64encode(ciphertext).decode("utf-8")
    return f"<xml><Encrypt><![CDATA[{encrypted}]]></Encrypt></xml>"


def parse_reply(xml: str) -> dict[str, str]:
    root = ET.fromstring(xml)
    return {child.tag: child.text or "" for child in root}


def parse_reply_root(xml: str | bytes) -> ET.Element:
    return ET.fromstring(xml)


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


def test_compatible_mode_image_callback_decrypts_and_saves_latest_result(tmp_path):
    encoding_key = "abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG"
    settings = Settings(
        wechat_token="local-token",
        wechat_appid="appid",
        wechat_secret="secret",
        wechat_encoding_aes_key=encoding_key,
        public_base_url="http://39.105.20.169",
        upload_dir=tmp_path,
    )
    wx = FakeWeChatClient()
    client = TestClient(create_app(settings=settings, wechat_client=wx))
    plain_xml = b"""
    <xml>
      <ToUserName><![CDATA[appid]]></ToUserName>
      <FromUserName><![CDATA[openid-1]]></FromUserName>
      <CreateTime>1723210000</CreateTime>
      <MsgType><![CDATA[image]]></MsgType>
      <MediaId><![CDATA[media-1]]></MediaId>
    </xml>
    """
    encrypted_body = encrypted_xml(plain_xml, "appid", encoding_key)
    encrypted_value = ET.fromstring(encrypted_body).findtext("Encrypt")

    response = client.post(
        "/wechat/callback",
        params=signed_encrypted_query("local-token", encrypted_value),
        content=encrypted_body,
        headers={"content-type": "application/xml"},
    )
    latest = client.post("/api/session/login", json={"code": "login-code"}).json()["latest"]

    assert response.status_code == 200
    assert latest["openid"] == "openid-1"
    assert latest["url"].startswith("http://39.105.20.169/files/")
    encrypted_reply = parse_reply(response.text)
    assert verify_wechat_message_signature(
        "local-token",
        encrypted_reply["MsgSignature"],
        encrypted_reply["TimeStamp"],
        encrypted_reply["Nonce"],
        encrypted_reply["Encrypt"],
    )
    reply = parse_reply_root(decrypt_wechat_xml(encrypted_reply["Encrypt"], encoding_key, "appid"))
    assert reply.findtext("ToUserName") == "openid-1"
    assert reply.findtext("FromUserName") == "appid"
    assert reply.findtext("MsgType") == "image"
    assert reply.findtext("Image/MediaId") == "reply-media-1"
    assert wx.uploaded_media == [(b"\x89PNG\r\nimage-data", "image/png", latest["filename"])]


def test_image_callback_saves_latest_result_for_user(tmp_path):
    settings = Settings(
        wechat_token="local-token",
        wechat_appid="appid",
        wechat_secret="secret",
        public_base_url="http://39.105.20.169",
        upload_dir=tmp_path,
    )
    wx = FakeWeChatClient()
    client = TestClient(create_app(settings=settings, wechat_client=wx))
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
    assert latest["openid"] == "openid-1"
    assert latest["url"].startswith("http://39.105.20.169/files/")
    reply = parse_reply_root(response.text)
    assert reply.findtext("ToUserName") == "openid-1"
    assert reply.findtext("FromUserName") == "appid"
    assert reply.findtext("MsgType") == "image"
    assert reply.findtext("Image/MediaId") == "reply-media-1"
    assert wx.uploaded_media == [(b"\x89PNG\r\nimage-data", "image/png", latest["filename"])]


def test_image_callback_falls_back_to_link_when_upload_reply_fails(tmp_path):
    settings = Settings(
        wechat_token="local-token",
        wechat_appid="appid",
        wechat_secret="secret",
        public_base_url="http://39.105.20.169",
        upload_dir=tmp_path,
    )
    wx = FailingUploadWeChatClient()
    client = TestClient(create_app(settings=settings, wechat_client=wx))
    xml = b"""
    <xml>
      <ToUserName><![CDATA[appid]]></ToUserName>
      <FromUserName><![CDATA[openid-1]]></FromUserName>
      <MsgType><![CDATA[image]]></MsgType>
      <MediaId><![CDATA[media-1]]></MediaId>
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
    assert wx.uploaded_media == [(b"\x89PNG\r\nimage-data", "image/png", latest["filename"])]
    reply = parse_reply(response.text)
    assert reply["MsgType"] == "text"
    assert latest["url"] in reply["Content"]


def test_non_image_callback_logs_diagnostic_message(tmp_path, caplog):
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
      <MsgType><![CDATA[text]]></MsgType>
      <Content><![CDATA[hello]]></Content>
    </xml>
    """

    with caplog.at_level(logging.INFO, logger="app.main"):
        response = client.post(
            "/wechat/callback",
            params=signed_query("local-token"),
            content=xml,
            headers={"content-type": "application/xml"},
        )

    assert response.status_code == 200
    assert "wechat_callback msg_type=text has_media_id=False" in caplog.text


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
