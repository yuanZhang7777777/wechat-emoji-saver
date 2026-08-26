# Ubuntu Deployment

Target OS: Ubuntu 24.04.

This guide intentionally uses placeholders for secrets. Do not commit the real server password, `WECHAT_SECRET`, `WECHAT_TOKEN`, or `EncodingAESKey`.

## 1. Install Runtime

```bash
sudo apt update
sudo apt install -y python3.12 python3.12-venv git
```

## 2. Prepare App

```bash
sudo mkdir -p /opt/wechat-emoji-saver
sudo chown "$USER:$USER" /opt/wechat-emoji-saver
git clone https://github.com/yuanZhang7777777/wechat-emoji-saver.git /opt/wechat-emoji-saver
cd /opt/wechat-emoji-saver/backend
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
mkdir -p /var/lib/wechat-emoji-saver/uploads
```

The backend serves only `/var/lib/wechat-emoji-saver/uploads/files` publicly. Metadata stays in `/var/lib/wechat-emoji-saver/uploads/index.json`.

Create `/etc/wechat-emoji-saver.env`:

```bash
WECHAT_TOKEN=replace-with-message-token
WECHAT_APPID=replace-with-mini-program-appid
WECHAT_SECRET=replace-with-mini-program-secret
WECHAT_ENCODING_AES_KEY=replace-with-message-encryption-key
PUBLIC_BASE_URL=https://39.105.20.169
UPLOAD_DIR=/var/lib/wechat-emoji-saver/uploads
MAX_IMAGE_BYTES=10485760
FILE_TTL_SECONDS=86400
CLEANUP_INTERVAL_SECONDS=3600
```

Lock down the environment file:

```bash
sudo chown root:root /etc/wechat-emoji-saver.env
sudo chmod 600 /etc/wechat-emoji-saver.env
```

## 3. systemd Service

Create `/etc/systemd/system/wechat-emoji-saver.service`:

```ini
[Unit]
Description=WeChat Emoji Saver API
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/opt/wechat-emoji-saver/backend
EnvironmentFile=/etc/wechat-emoji-saver.env
Environment=PYTHONPATH=/opt/wechat-emoji-saver/backend
ExecStart=/opt/wechat-emoji-saver/backend/.venv/bin/uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000
Restart=always
RestartSec=3
User=root

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wechat-emoji-saver
sudo systemctl status wechat-emoji-saver --no-pager
curl http://127.0.0.1:8000/health
```

## 4. Public IP Callback

If running without Nginx, open port `8000` in the server firewall/security group and set:

```text
PUBLIC_BASE_URL=http://39.105.20.169:8000
WeChat callback URL=http://39.105.20.169:8000/wechat/callback
```

If you want port `80`, use Nginx as a reverse proxy and keep Uvicorn on localhost.

If the server already has a default HTTP or HTTPS site for `39.105.20.169`, add only these route-specific locations before that site's default `location /` handler instead of replacing the whole site:

```nginx
location ^~ /wechat/ {
    client_max_body_size 12m;
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto http;
}

location ^~ /api/ {
    client_max_body_size 12m;
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto http;
}

location ^~ /files/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto http;
}

location = /health {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto http;
}
```

Use `https` for `X-Forwarded-Proto` in the HTTPS server block.

## 5. Optional Nginx Reverse Proxy

```bash
sudo apt install -y nginx
```

Create `/etc/nginx/sites-available/wechat-emoji-saver`:

```nginx
server {
    listen 80;
    server_name 39.105.20.169;

    client_max_body_size 12m;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable:

```bash
sudo ln -s /etc/nginx/sites-available/wechat-emoji-saver /etc/nginx/sites-enabled/wechat-emoji-saver
sudo nginx -t
sudo systemctl reload nginx
curl http://39.105.20.169/health
```

## 6. WeChat Mini Program Settings

In WeChat admin:

- Message push URL: `https://39.105.20.169/wechat/callback`
- Token: same as `WECHAT_TOKEN`
- EncodingAESKey: same as `WECHAT_ENCODING_AES_KEY`
- Request/download legal domain: configure the same host used by `PUBLIC_BASE_URL`

If the platform refuses public-IP-only production settings, keep the code unchanged and replace only the public URL/deployment config with a domain plus HTTPS certificate.
