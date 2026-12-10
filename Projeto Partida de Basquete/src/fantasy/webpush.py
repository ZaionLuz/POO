"""Web Push sem dependências extras (VAPID RFC 8292 + criptografia aes128gcm RFC 8291).

Configuração: VAPID_PRIVATE_KEY (PEM ou base64url do escalar) e VAPID_SUBJECT (mailto:...).
Gere as chaves com:  python -m src.fantasy vapid
"""
from __future__ import annotations

import base64
import json
import logging
import os
import struct
import time
from typing import Optional
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

log = logging.getLogger(__name__)


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64u_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def generate_vapid_keys() -> tuple[str, str]:
    """Retorna (privada base64url, pública base64url para o navegador)."""
    key = ec.generate_private_key(ec.SECP256R1())
    priv = key.private_numbers().private_value.to_bytes(32, "big")
    return b64u(priv), public_key_b64(key)


def public_key_b64(key: ec.EllipticCurvePrivateKey) -> str:
    return b64u(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))


def load_private_key(value: str) -> ec.EllipticCurvePrivateKey:
    value = value.strip()
    if value.startswith("-----BEGIN"):
        return serialization.load_pem_private_key(value.encode(), password=None)
    return ec.derive_private_key(int.from_bytes(b64u_decode(value), "big"), ec.SECP256R1())


class WebPush:
    def __init__(self, private_key: Optional[str] = None, subject: Optional[str] = None):
        raw = private_key or os.environ.get("VAPID_PRIVATE_KEY")
        self.key = load_private_key(raw) if raw else None
        self.subject = subject or os.environ.get("VAPID_SUBJECT", "mailto:admin@example.com")

    @property
    def enabled(self) -> bool:
        return self.key is not None

    @property
    def public_key(self) -> Optional[str]:
        return public_key_b64(self.key) if self.key else None

    def _vapid_header(self, endpoint: str) -> str:
        url = urlparse(endpoint)
        header = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
        claims = b64u(json.dumps({"aud": f"{url.scheme}://{url.netloc}", "exp": int(time.time()) + 12 * 3600,
                                  "sub": self.subject}).encode())
        signing_input = f"{header}.{claims}".encode()
        r, s = decode_dss_signature(self.key.sign(signing_input, ec.ECDSA(hashes.SHA256())))
        jwt = f"{header}.{claims}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
        return f"vapid t={jwt}, k={self.public_key}"

    @staticmethod
    def encrypt(payload: bytes, p256dh: str, auth: str) -> bytes:
        """Criptografa a mensagem para a assinatura do navegador (content-encoding aes128gcm)."""
        ua_public = b64u_decode(p256dh)
        auth_secret = b64u_decode(auth)
        ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
        as_private = ec.generate_private_key(ec.SECP256R1())
        as_public = as_private.public_key().public_bytes(serialization.Encoding.X962,
                                                         serialization.PublicFormat.UncompressedPoint)
        shared = as_private.exchange(ec.ECDH(), ua_key)
        ikm = HKDF(hashes.SHA256(), 32, auth_secret, b"WebPush: info\x00" + ua_public + as_public).derive(shared)
        salt = os.urandom(16)
        cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
        nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
        body = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)
        record_size = 4096
        return salt + struct.pack("!IB", record_size, len(as_public)) + as_public + body

    def send(self, subscription: dict, data: dict, ttl: int = 86400) -> int:
        """Envia; retorna o status HTTP (404/410 = assinatura expirada, deve ser apagada)."""
        if not self.enabled:
            return 0
        endpoint = subscription["endpoint"]
        keys = subscription["keys"]
        body = self.encrypt(json.dumps(data).encode(), keys["p256dh"], keys["auth"])
        headers = {"Authorization": self._vapid_header(endpoint), "Content-Encoding": "aes128gcm",
                   "Content-Type": "application/octet-stream", "TTL": str(ttl), "Urgency": "normal"}
        try:
            return httpx.post(endpoint, content=body, headers=headers, timeout=10).status_code
        except httpx.HTTPError as exc:
            log.warning("Push falhou para %s: %s", urlparse(endpoint).netloc, exc)
            return 0
