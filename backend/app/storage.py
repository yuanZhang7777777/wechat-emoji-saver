from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path


class ImageTooLargeError(ValueError):
    pass


@dataclass
class SavedImage:
    id: str
    openid: str
    filename: str
    url: str
    content_type: str
    size: int
    created_at: float


class TemporaryImageStore:
    def __init__(
        self,
        root: Path,
        public_base_url: str,
        max_image_bytes: int,
        ttl_seconds: int,
        index_path: Path | None = None,
    ) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.public_base_url = public_base_url.rstrip("/")
        self.max_image_bytes = max_image_bytes
        self.ttl_seconds = ttl_seconds
        self.index_path = index_path or (self.root / "index.json")
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.records = self._read_index()

    def save_image(self, openid: str, content: bytes, content_type: str | None) -> SavedImage:
        if len(content) > self.max_image_bytes:
            raise ImageTooLargeError(f"image exceeds {self.max_image_bytes} bytes")

        image_id = uuid.uuid4().hex
        ext = _extension_for_content_type(content_type)
        filename = f"{image_id}{ext}"
        target = self.root / filename
        target.write_bytes(content)

        saved = SavedImage(
            id=image_id,
            openid=openid,
            filename=filename,
            url=f"{self.public_base_url}/files/{filename}",
            content_type=content_type or "application/octet-stream",
            size=len(content),
            created_at=time.time(),
        )
        self.records[image_id] = saved
        self._write_index()
        return saved

    def latest_for_openid(self, openid: str) -> SavedImage | None:
        live = [item for item in self.records.values() if item.openid == openid]
        if not live:
            return None
        return max(live, key=lambda item: item.created_at)

    def cleanup_expired(self, now: float | None = None) -> int:
        current = time.time() if now is None else now
        expired = [
            image_id
            for image_id, item in self.records.items()
            if current - item.created_at > self.ttl_seconds
        ]

        for image_id in expired:
            item = self.records.pop(image_id)
            target = self.root / item.filename
            if target.exists():
                target.unlink()

        if expired:
            self._write_index()
        return len(expired)

    def _read_index(self) -> dict[str, SavedImage]:
        if not self.index_path.exists():
            return {}
        data = json.loads(self.index_path.read_text(encoding="utf-8"))
        return {key: SavedImage(**value) for key, value in data.items()}

    def _write_index(self) -> None:
        data = {key: asdict(value) for key, value in self.records.items()}
        self.index_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _extension_for_content_type(content_type: str | None) -> str:
    mapping = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
    }
    if not content_type:
        return ".img"
    return mapping.get(content_type.split(";")[0].strip().lower(), ".img")
