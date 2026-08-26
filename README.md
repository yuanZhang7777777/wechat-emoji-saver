# WeChat Emoji Saver

微信表情包保存工具 MVP：用户向公众号或小程序客服会话发送图片；后端接收微信消息回调，保存图片到短期本地目录，并在公众号回包里直接返回图片，失败时返回下载链接。

## Current Scope

- 小程序端：原生微信小程序，两页。
- 后端：FastAPI。
- 存储：服务器本地短期目录。
- 安全：微信签名校验、图片大小限制、短期清理。
- 回调模式：支持明文 XML 和兼容模式 AES XML 消息。
- 公网地址：`PUBLIC_BASE_URL` 可以先用公网 IP，例如 `https://39.105.20.169`。

## Backend Local Run

```powershell
cd backend
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
Copy-Item ..\\.env.example ..\\.env
$env:PYTHONPATH='.'
uvicorn app.main:create_app --factory --env-file ..\\.env --host 0.0.0.0 --port 8000
```

The real `.env` values must stay outside Git.

`WECHAT_ENCODING_AES_KEY` is required for compatible-mode encrypted callbacks.

## WeChat Callback

Configure the official account or mini program message push URL as:

```text
https://39.105.20.169/wechat/callback
```

Use the same `WECHAT_TOKEN` value in WeChat's message-push Token field and in the server environment. Use `兼容模式` plus `XML` when WeChat requires encryption support. The backend validates `msg_signature`, decrypts `Encrypt` with `WECHAT_ENCODING_AES_KEY` when `encrypt_type=aes` is present, and encrypts passive replies for encrypted callbacks. Image callbacks are saved, uploaded back to WeChat as temporary media, and answered as image messages. If the WeChat upload fails, the backend falls back to a text download link.

Backend endpoints:

- `GET /wechat/callback`: WeChat URL verification.
- `POST /wechat/callback`: message callback; `MsgType=image` saves the media and replies with an image message, falling back to the saved image URL.
- `POST /api/session/login`: mini program sends `wx.login` code and receives latest image metadata.
- `GET /files/{filename}`: saved short-term image file.
- `GET /health`: health check.

Useful official docs:

- Official account passive replies: <https://developers.weixin.qq.com/doc/offiaccount/Message_Management/Passive_user_reply_message.html>
- Official account temporary media upload: <https://developers.weixin.qq.com/doc/offiaccount/Asset_Management/New_temporary_materials.html>
- Customer service temporary media: <https://developers.weixin.qq.com/miniprogram/dev/api-backend/open-api/customer-message/customerServiceMessage.getTempMedia.html>
- Code to session: <https://developers.weixin.qq.com/miniprogram/dev/OpenApiDoc/user-login/code2Session.html>

## Mini Program

Open the repository root in WeChat DevTools. The root `project.config.json` points DevTools to the `miniprogram` directory. If DevTools still reports that `app.json` is missing, import `miniprogram` directly.

Before previewing on a real device:

1. Replace `touristappid` in `miniprogram/project.config.json`.
2. Set `API_BASE_URL` in `miniprogram/utils/config.js`.
3. Configure request/downloadFile legal domain rules in the WeChat mini program admin panel when moving beyond local debug mode.

## Tests

```powershell
$env:PYTHONPATH='backend'
pytest backend/tests -q
```

## Retention Defaults

- Max image size: `10MB`.
- File retention: `24 hours`.
- Cleanup interval: `1 hour`.
- Public images are stored under `UPLOAD_DIR/files`; metadata stays in `UPLOAD_DIR/index.json` and is not mounted publicly.
- In production, set `UPLOAD_DIR` to an absolute directory outside release folders, for example `/var/lib/wechat-emoji-saver/uploads`.

Change these through environment variables in `.env` or the server's `systemd` environment file.
