import time

import pytest

from app.storage import ImageTooLargeError, TemporaryImageStore


def test_store_saves_image_and_returns_public_url(tmp_path):
    store = TemporaryImageStore(
        root=tmp_path,
        public_base_url="http://39.105.20.169",
        max_image_bytes=1024,
        ttl_seconds=86400,
    )

    saved = store.save_image("openid-1", b"\x89PNG\r\n", "image/png")

    assert saved.openid == "openid-1"
    assert saved.url.startswith("http://39.105.20.169/files/")
    assert (tmp_path / saved.filename).read_bytes() == b"\x89PNG\r\n"
    assert store.latest_for_openid("openid-1") == saved


def test_store_rejects_images_over_size_limit(tmp_path):
    store = TemporaryImageStore(
        root=tmp_path,
        public_base_url="http://39.105.20.169",
        max_image_bytes=4,
        ttl_seconds=86400,
    )

    with pytest.raises(ImageTooLargeError):
        store.save_image("openid-1", b"12345", "image/png")


def test_cleanup_removes_expired_files_and_records(tmp_path):
    store = TemporaryImageStore(
        root=tmp_path,
        public_base_url="http://39.105.20.169",
        max_image_bytes=1024,
        ttl_seconds=1,
    )
    saved = store.save_image("openid-1", b"data", "image/jpeg")

    old = time.time() - 10
    target = tmp_path / saved.filename
    target.touch()
    target.write_bytes(b"data")
    import os

    os.utime(target, (old, old))
    store.records[saved.id].created_at = old
    store._write_index()

    removed = store.cleanup_expired(now=time.time())

    assert removed == 1
    assert not target.exists()
    assert store.latest_for_openid("openid-1") is None
