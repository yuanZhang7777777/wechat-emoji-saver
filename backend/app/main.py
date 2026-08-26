from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import asdict
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import Settings
from .security import build_wechat_signature, verify_wechat_message_signature, verify_wechat_signature
from .storage import ImageTooLargeError, TemporaryImageStore
from .wechat import HttpWeChatClient, WeChatClient
from .wechat_crypto import WeChatCryptoError, decrypt_wechat_xml, encrypt_wechat_xml
from .xml_messages import build_image_reply, build_text_reply, parse_wechat_xml

logger = logging.getLogger(__name__)


class LoginRequest(BaseModel):
    code: str


def create_app(settings: Settings | None = None, wechat_client: WeChatClient | None = None) -> FastAPI:
    app_settings = settings or Settings.from_env()
    files_dir = app_settings.upload_dir / "files"
    store = TemporaryImageStore(
        root=files_dir,
        public_base_url=app_settings.public_base_url,
        max_image_bytes=app_settings.max_image_bytes,
        ttl_seconds=app_settings.file_ttl_seconds,
        index_path=app_settings.upload_dir / "index.json",
    )
    wx = wechat_client or HttpWeChatClient(app_settings.wechat_appid, app_settings.wechat_secret)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.cleanup_task = asyncio.create_task(_cleanup_loop(store, app_settings))
        try:
            yield
        finally:
            task = getattr(app.state, "cleanup_task", None)
            if task:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(title="WeChat Emoji Saver", lifespan=lifespan)
    app.state.settings = app_settings
    app.state.store = store
    app.state.wechat_client = wx
    app.mount("/files", StaticFiles(directory=files_dir), name="files")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/wechat/callback", response_class=PlainTextResponse)
    async def verify_callback(
        signature: str = Query(""),
        timestamp: str = Query(""),
        nonce: str = Query(""),
        echostr: str = Query(""),
    ) -> str:
        if not verify_wechat_signature(app_settings.wechat_token, signature, timestamp, nonce):
            raise HTTPException(status_code=403, detail="invalid signature")
        return echostr

    @app.post("/wechat/callback", response_class=PlainTextResponse)
    async def receive_callback(
        request: Request,
        signature: str = Query(""),
        msg_signature: str = Query(""),
        timestamp: str = Query(""),
        nonce: str = Query(""),
        encrypt_type: str = Query(""),
    ) -> str:
        if not verify_wechat_signature(app_settings.wechat_token, signature, timestamp, nonce):
            raise HTTPException(status_code=403, detail="invalid signature")

        body = await request.body()
        encrypted_request = False
        try:
            message = parse_wechat_xml(body)
            encrypted_request = encrypt_type == "aes" or "Encrypt" in message
            if encrypted_request:
                message = _decrypt_callback_message(
                    message=message,
                    settings=app_settings,
                    msg_signature=msg_signature,
                    timestamp=timestamp,
                    nonce=nonce,
                )
        except Exception as exc:
            raise HTTPException(status_code=400, detail="invalid xml") from exc

        logger.warning(
            "wechat_callback msg_type=%s has_media_id=%s content_len=%s content_preview=%r",
            message.get("MsgType", ""),
            bool(message.get("MediaId")),
            len(message.get("Content", "")),
            message.get("Content", "")[:80],
        )

        if message.get("MsgType") != "image":
            return "success"

        openid = message.get("FromUserName")
        media_id = message.get("MediaId")
        if not openid or not media_id:
            logger.warning("Image callback missing openid or media_id")
            return "success"

        try:
            content, content_type = await wx.download_temp_media(media_id)
            saved = store.save_image(openid=openid, content=content, content_type=content_type)
        except ImageTooLargeError:
            logger.warning("Rejected oversized image for openid=%s", openid)
            return _text_reply(message, "图片太大，暂时无法保存。", encrypted_request, app_settings, timestamp, nonce)
        except Exception:
            logger.exception("Failed to process image callback")
            raise HTTPException(status_code=502, detail="failed to process media")

        try:
            reply_media_id = await wx.upload_temp_media(content, content_type, saved.filename)
        except Exception:
            logger.exception("Failed to upload image reply media")
            return _text_reply(message, f"表情处理完成：\n{saved.url}", encrypted_request, app_settings, timestamp, nonce)
        return _image_reply(message, reply_media_id, encrypted_request, app_settings, timestamp, nonce)

    @app.post("/api/session/login")
    async def login(payload: LoginRequest) -> dict[str, Any]:
        try:
            openid = await wx.code_to_openid(payload.code)
        except Exception as exc:
            raise HTTPException(status_code=502, detail="wechat login failed") from exc

        latest = store.latest_for_openid(openid)
        return {"openid": openid, "latest": asdict(latest) if latest else None}

    return app


def _decrypt_callback_message(
    message: dict[str, str],
    settings: Settings,
    msg_signature: str,
    timestamp: str,
    nonce: str,
) -> dict[str, str]:
    encrypted = message.get("Encrypt", "")
    if not settings.wechat_encoding_aes_key:
        raise WeChatCryptoError("missing EncodingAESKey")
    if not verify_wechat_message_signature(
        settings.wechat_token,
        msg_signature,
        timestamp,
        nonce,
        encrypted,
    ):
        raise WeChatCryptoError("invalid message signature")

    decrypted = decrypt_wechat_xml(
        encrypted=encrypted,
        encoding_aes_key=settings.wechat_encoding_aes_key,
        appid=settings.wechat_appid,
    )
    return parse_wechat_xml(decrypted)


def _text_reply(
    message: dict[str, str],
    content: str,
    encrypted_request: bool,
    settings: Settings,
    timestamp: str,
    nonce: str,
) -> str:
    plain = build_text_reply(
        to_user=message.get("FromUserName", ""),
        from_user=message.get("ToUserName", ""),
        content=content,
    )
    return _format_reply(plain, encrypted_request, settings, timestamp, nonce)


def _image_reply(
    message: dict[str, str],
    media_id: str,
    encrypted_request: bool,
    settings: Settings,
    timestamp: str,
    nonce: str,
) -> str:
    plain = build_image_reply(
        to_user=message.get("FromUserName", ""),
        from_user=message.get("ToUserName", ""),
        media_id=media_id,
    )
    return _format_reply(plain, encrypted_request, settings, timestamp, nonce)


def _format_reply(
    plain: str,
    encrypted_request: bool,
    settings: Settings,
    timestamp: str,
    nonce: str,
) -> str:
    if not encrypted_request:
        return plain
    if not settings.wechat_encoding_aes_key:
        raise WeChatCryptoError("missing EncodingAESKey")
    response_timestamp = timestamp or str(int(time.time()))
    response_nonce = nonce or "nonce"
    encrypted = encrypt_wechat_xml(
        plain_xml=plain.encode("utf-8"),
        encoding_aes_key=settings.wechat_encoding_aes_key,
        appid=settings.wechat_appid,
    )
    msg_signature = build_wechat_signature(settings.wechat_token, response_timestamp, response_nonce, encrypted)
    return (
        "<xml>"
        f"<Encrypt><![CDATA[{encrypted}]]></Encrypt>"
        f"<MsgSignature><![CDATA[{msg_signature}]]></MsgSignature>"
        f"<TimeStamp>{response_timestamp}</TimeStamp>"
        f"<Nonce><![CDATA[{response_nonce}]]></Nonce>"
        "</xml>"
    )


async def _cleanup_loop(store: TemporaryImageStore, settings: Settings) -> None:
    while True:
        store.cleanup_expired()
        await asyncio.sleep(settings.cleanup_interval_seconds)
