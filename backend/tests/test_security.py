import hashlib

from app.security import verify_wechat_message_signature, verify_wechat_signature


def test_valid_wechat_signature_is_accepted():
    token = "local-token"
    timestamp = "1723210000"
    nonce = "nonce-123"
    raw = "".join(sorted([token, timestamp, nonce]))
    signature = hashlib.sha1(raw.encode("utf-8")).hexdigest()

    assert verify_wechat_signature(token, signature, timestamp, nonce)


def test_invalid_wechat_signature_is_rejected():
    assert not verify_wechat_signature("local-token", "bad", "1723210000", "nonce-123")


def test_valid_encrypted_message_signature_is_accepted():
    token = "local-token"
    timestamp = "1723210000"
    nonce = "nonce-123"
    encrypted = "encrypted-payload"
    raw = "".join(sorted([token, timestamp, nonce, encrypted]))
    signature = hashlib.sha1(raw.encode("utf-8")).hexdigest()

    assert verify_wechat_message_signature(token, signature, timestamp, nonce, encrypted)
