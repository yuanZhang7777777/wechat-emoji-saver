from __future__ import annotations

import base64
import os
import struct

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


class WeChatCryptoError(ValueError):
    pass


def decrypt_wechat_xml(encrypted: str, encoding_aes_key: str, appid: str) -> bytes:
    key = _aes_key(encoding_aes_key)
    try:
        ciphertext = base64.b64decode(encrypted)
    except Exception as exc:
        raise WeChatCryptoError("invalid encrypted message encoding") from exc

    decryptor = Cipher(algorithms.AES(key), modes.CBC(key[:16])).decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    plain = _pkcs7_unpad(padded)

    if len(plain) < 20:
        raise WeChatCryptoError("decrypted message is too short")

    xml_len = struct.unpack("!I", plain[16:20])[0]
    xml_start = 20
    xml_end = xml_start + xml_len
    xml = plain[xml_start:xml_end]
    from_appid = plain[xml_end:].decode("utf-8")
    if from_appid != appid:
        raise WeChatCryptoError("decrypted appid does not match")
    return xml


def encrypt_wechat_xml(plain_xml: bytes, encoding_aes_key: str, appid: str) -> str:
    key = _aes_key(encoding_aes_key)
    content = os.urandom(16) + struct.pack("!I", len(plain_xml)) + plain_xml + appid.encode("utf-8")
    encryptor = Cipher(algorithms.AES(key), modes.CBC(key[:16])).encryptor()
    ciphertext = encryptor.update(_pkcs7_pad(content)) + encryptor.finalize()
    return base64.b64encode(ciphertext).decode("utf-8")


def _aes_key(encoding_aes_key: str) -> bytes:
    if len(encoding_aes_key) != 43:
        raise WeChatCryptoError("invalid EncodingAESKey length")
    try:
        key = base64.b64decode(encoding_aes_key + "=")
    except Exception as exc:
        raise WeChatCryptoError("invalid encrypted message encoding") from exc
    if len(key) != 32:
        raise WeChatCryptoError("invalid AES key length")
    return key


def _pkcs7_pad(content: bytes) -> bytes:
    pad_len = 32 - (len(content) % 32)
    return content + bytes([pad_len]) * pad_len


def _pkcs7_unpad(padded: bytes) -> bytes:
    if not padded:
        raise WeChatCryptoError("empty decrypted message")

    pad_len = padded[-1]
    if pad_len < 1 or pad_len > 32:
        raise WeChatCryptoError("invalid PKCS#7 padding")
    if padded[-pad_len:] != bytes([pad_len]) * pad_len:
        raise WeChatCryptoError("invalid PKCS#7 padding")
    return padded[:-pad_len]
