from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    wechat_token: str
    wechat_appid: str
    wechat_secret: str
    wechat_encoding_aes_key: str | None = None
    public_base_url: str = "http://127.0.0.1:8000"
    upload_dir: Path = Path("uploads")
    max_image_bytes: int = 10 * 1024 * 1024
    file_ttl_seconds: int = 24 * 60 * 60
    cleanup_interval_seconds: int = 60 * 60

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            wechat_token=_required_env("WECHAT_TOKEN"),
            wechat_appid=_required_env("WECHAT_APPID"),
            wechat_secret=_required_env("WECHAT_SECRET"),
            wechat_encoding_aes_key=os.getenv("WECHAT_ENCODING_AES_KEY"),
            public_base_url=os.getenv("PUBLIC_BASE_URL", cls.public_base_url).rstrip("/"),
            upload_dir=Path(os.getenv("UPLOAD_DIR", str(cls.upload_dir))),
            max_image_bytes=int(os.getenv("MAX_IMAGE_BYTES", str(cls.max_image_bytes))),
            file_ttl_seconds=int(os.getenv("FILE_TTL_SECONDS", str(cls.file_ttl_seconds))),
            cleanup_interval_seconds=int(
                os.getenv("CLEANUP_INTERVAL_SECONDS", str(cls.cleanup_interval_seconds))
            ),
        )


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value
