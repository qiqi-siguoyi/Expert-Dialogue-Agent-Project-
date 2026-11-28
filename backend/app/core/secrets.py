import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class SecretCipher:
    def __init__(self, master_key: str) -> None:
        if len(master_key) < 32:
            raise ValueError("secret encryption key must be at least 32 characters")
        self._key = hashlib.sha256(master_key.encode("utf-8")).digest()

    def encrypt(self, value: str) -> str:
        nonce = os.urandom(12)
        encrypted = AESGCM(self._key).encrypt(
            nonce,
            value.encode("utf-8"),
            b"xiaowei-secret-v1",
        )
        return base64.urlsafe_b64encode(nonce + encrypted).decode("ascii")

    def decrypt(self, value: str) -> str:
        payload = base64.urlsafe_b64decode(value.encode("ascii"))
        if len(payload) <= 12:
            raise ValueError("invalid encrypted secret")
        return AESGCM(self._key).decrypt(
            payload[:12],
            payload[12:],
            b"xiaowei-secret-v1",
        ).decode("utf-8")
