# WeChat Emoji Saver Design

## Goal

Build a minimal WeChat emoji saver with a FastAPI backend that lets a user send an image emoji through WeChat official-account or customer-service messages, then receive the image back in chat or a fallback short-term image URL.

## Scope

- Native WeChat mini program with one send page and one result/save page.
- FastAPI backend that receives WeChat official-account or customer-service message callbacks.
- WeChat XML callbacks in plaintext mode and compatible AES mode.
- Local temporary file storage on the server.
- Short-term retention with automatic cleanup.
- Public base URL configurable as an IP address first, for example `http://39.105.20.169`, and replaceable by a domain later.

## Non-Goals

- No object storage in the first version.
- No user account system beyond `wx.login` to resolve `openid`.
- No server password, app secret, token, or key committed to the repository.

## Architecture

The mini program has two pages. The index page uses `open-type="contact"` so the user can send a WeChat customer service image message. The result page calls `wx.login`, sends the code to the backend, receives the latest saved image for that `openid`, displays it, and saves it through `wx.saveImageToPhotosAlbum`.

The backend exposes a WeChat callback endpoint and a small mini-program API. The callback endpoint validates WeChat's SHA-1 signature, accepts GET verification requests, and handles POST XML messages. For compatible mode, requests with `encrypt_type=aes` must also pass `msg_signature` validation before the `Encrypt` payload is decrypted with `EncodingAESKey`, and passive replies are encrypted with the same key. When the resulting message has `MsgType=image`, it downloads the image by `MediaId`, stores it in a temporary local directory, records the latest image for `FromUserName`, uploads the saved image back to WeChat as temporary media, and replies with an image message. If the upload back to WeChat fails, it replies with the saved image URL.

The backend exposes the saved images under `/files/...` and returns absolute URLs based on `PUBLIC_BASE_URL`. A background cleanup task deletes files and records older than the configured TTL.

## Security

- Verify WeChat callback signatures using `WECHAT_TOKEN`, `timestamp`, and `nonce`.
- Verify encrypted message signatures using `WECHAT_TOKEN`, `timestamp`, `nonce`, and `Encrypt`.
- Decrypt compatible-mode AES payloads with `WECHAT_ENCODING_AES_KEY` and reject mismatched AppID values.
- Keep real secrets in `.env` or server environment only.
- Enforce a maximum image size of `10MB` by default.
- Retain files for `24 hours` by default.
- Store files under a configured upload directory and generate server-side filenames.
- Do not trust file names from WeChat or client input.

## Deployment

The intended production target is Ubuntu 24.04 on the user's cloud server. The first deployment can use the public IP as `PUBLIC_BASE_URL`; if the WeChat platform rejects IP-only callback configuration, the code remains unchanged and only `PUBLIC_BASE_URL` plus Nginx/HTTPS configuration need to change.

The service should run as `FastAPI + Uvicorn`, kept alive by `systemd`, with optional Nginx reverse proxy once a domain or HTTPS certificate is ready.
