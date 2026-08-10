from __future__ import annotations

import hashlib
import hmac


def verify_wechat_signature(token: str, signature: str, timestamp: str, nonce: str) -> bool:
    if not token or not signature or not timestamp or not nonce:
        return False

    raw = "".join(sorted([token, timestamp, nonce]))
    expected = hashlib.sha1(raw.encode("utf-8")).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_wechat_message_signature(
    token: str,
    msg_signature: str,
    timestamp: str,
    nonce: str,
    encrypted: str,
) -> bool:
    if not token or not msg_signature or not timestamp or not nonce or not encrypted:
        return False

    raw = "".join(sorted([token, timestamp, nonce, encrypted]))
    expected = hashlib.sha1(raw.encode("utf-8")).hexdigest()
    return hmac.compare_digest(expected, msg_signature)
