# WeChat Emoji Saver Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first runnable mini program and FastAPI backend for saving WeChat customer-service image messages as short-lived result images.

**Architecture:** The backend is a small FastAPI app with dependency-injected WeChat API calls, isolated signature, XML, and storage helpers, and local static file serving for saved images. The mini program is native WeChat markup with an index page for `open-type="contact"` and a result page that logs in, fetches the latest image, displays it, and saves it to the album.

**Tech Stack:** Python 3.12+, FastAPI, Uvicorn, HTTPX, pytest, native WeChat mini program files.

## Global Constraints

- Public base URL must be configurable and must allow an IP value such as `http://39.105.20.169`.
- MVP supports WeChat XML callbacks in plaintext mode and compatible AES mode.
- Default maximum image size is `10MB`.
- Default file retention is `24 hours`.
- Use local temporary server storage first.
- Do not commit real server passwords, WeChat app secrets, tokens, or EncodingAESKey values.
- Keep implementation small and avoid object storage until it is needed.

---

### Task 1: Backend Security, Storage, And Callback Core

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/security.py`
- Create: `backend/app/wechat_crypto.py`
- Create: `backend/app/storage.py`
- Create: `backend/app/xml_messages.py`
- Create: `backend/app/wechat.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/test_security.py`
- Create: `backend/tests/test_storage.py`
- Create: `backend/tests/test_callback.py`

**Interfaces:**
- Produces: `Settings.from_env() -> Settings`
- Produces: `verify_wechat_signature(token: str, signature: str, timestamp: str, nonce: str) -> bool`
- Produces: `verify_wechat_message_signature(token: str, msg_signature: str, timestamp: str, nonce: str, encrypted: str) -> bool`
- Produces: `decrypt_wechat_xml(encrypted: str, encoding_aes_key: str, appid: str) -> bytes`
- Produces: `TemporaryImageStore.save_image(openid: str, content: bytes, content_type: str | None) -> SavedImage`
- Produces: `TemporaryImageStore.latest_for_openid(openid: str) -> SavedImage | None`
- Produces: `parse_wechat_xml(body: bytes) -> dict[str, str]`
- Produces: `create_app(settings: Settings | None = None, wechat_client: WeChatClient | None = None) -> FastAPI`

- [x] **Step 1: Write failing backend tests**

```python
def test_valid_wechat_signature_is_accepted():
    assert verify_wechat_signature("token", known_signature, "123", "abc")

def test_store_rejects_images_over_size_limit(tmp_path):
    store = TemporaryImageStore(tmp_path, "http://127.0.0.1", max_image_bytes=4, ttl_seconds=86400)
    with pytest.raises(ImageTooLargeError):
        store.save_image("openid", b"12345", "image/png")
```

- [x] **Step 2: Run tests and confirm missing production modules fail**

Run: `pytest backend/tests -q`
Expected: FAIL because `app.security`, `app.storage`, and `app.main` do not exist yet.

- [x] **Step 3: Implement the minimal backend modules**

Implement the interfaces listed above with local file storage, callback handling, and injectable WeChat client.

- [x] **Step 4: Run backend tests**

Run: `pytest backend/tests -q`
Expected: PASS.

### Task 2: Mini Program Skeleton

**Files:**
- Create: `miniprogram/app.js`
- Create: `miniprogram/app.json`
- Create: `miniprogram/app.wxss`
- Create: `miniprogram/project.config.json`
- Create: `miniprogram/sitemap.json`
- Create: `miniprogram/utils/config.js`
- Create: `miniprogram/pages/index/index.js`
- Create: `miniprogram/pages/index/index.json`
- Create: `miniprogram/pages/index/index.wxml`
- Create: `miniprogram/pages/index/index.wxss`
- Create: `miniprogram/pages/result/result.js`
- Create: `miniprogram/pages/result/result.json`
- Create: `miniprogram/pages/result/result.wxml`
- Create: `miniprogram/pages/result/result.wxss`

**Interfaces:**
- Consumes: backend `POST /api/session/login` returning `{"openid": "...", "latest": {...} | null}`.
- Produces: two-page mini program that can open WeChat customer service and save the latest result image.

- [x] **Step 1: Create native mini program files**

Create the two pages and shared config with `API_BASE_URL`.

- [x] **Step 2: Verify files are syntactically simple JSON/JS/WXML**

Run: PowerShell JSON parse checks for `app.json`, page JSON, `project.config.json`, and `sitemap.json`.

### Task 3: Documentation And Deployment Guide

**Files:**
- Create: `.gitignore`
- Create: `.env.example`
- Create: `README.md`
- Create: `docs/deploy-ubuntu.md`

**Interfaces:**
- Consumes: all backend and mini program paths from Tasks 1 and 2.
- Produces: setup, local run, WeChat configuration, IP-based deployment notes, and production secret handling guidance.

- [x] **Step 1: Document local setup**

Include commands for creating a virtual environment, installing dependencies, copying `.env.example`, and starting Uvicorn.

- [x] **Step 2: Document server deployment**

Include `systemd` and optional Nginx examples without secrets.

- [x] **Step 3: Run verification**

Run: `pytest backend/tests -q` and JSON parse checks.
