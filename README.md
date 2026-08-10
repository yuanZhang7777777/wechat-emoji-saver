# WeChat Emoji Saver

微信表情包保存工具 MVP：用户在小程序里点“发送表情包”，通过微信客服会话发送图片；后端接收客服消息回调，保存图片到短期本地目录；用户回到“保存结果图片”页面后保存到相册。

## Current Scope

- 小程序端：原生微信小程序，两页。
- 后端：FastAPI。
- 存储：服务器本地短期目录。
- 安全：微信签名校验、图片大小限制、短期清理。
- 回调模式：先支持明文 XML 消息。
- 公网地址：`PUBLIC_BASE_URL` 可以先用公网 IP，例如 `http://39.105.20.169`。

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

`WECHAT_ENCODING_AES_KEY` can be kept in `.env` for later encrypted callback support. The current MVP uses plaintext XML callbacks and does not read that value.

## WeChat Callback

Configure the mini program message push URL as:

```text
http://39.105.20.169/wechat/callback
```

Use the same `WECHAT_TOKEN` value in WeChat's message-push Token field and in the server environment. For the MVP, choose plaintext mode first. Encrypted mode needs AES message decryption and is intentionally not in this first pass.

Backend endpoints:

- `GET /wechat/callback`: WeChat URL verification.
- `POST /wechat/callback`: customer-service message callback.
- `POST /api/session/login`: mini program sends `wx.login` code and receives latest image metadata.
- `GET /files/{filename}`: saved short-term image file.
- `GET /health`: health check.

Useful official docs:

- Customer service temporary media: <https://developers.weixin.qq.com/miniprogram/dev/api-backend/open-api/customer-message/customerServiceMessage.getTempMedia.html>
- Code to session: <https://developers.weixin.qq.com/miniprogram/dev/OpenApiDoc/user-login/code2Session.html>

## Mini Program

Open the `miniprogram` directory in WeChat DevTools.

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

Change these through environment variables in `.env` or the server's `systemd` environment file.
