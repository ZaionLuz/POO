"""Conta: bloqueio de login, recuperação de senha, e-mail e notificações push (Web Push)."""
import json
import os
import re

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from src.fantasy import FantasyError, FantasyService, mailer
from src.fantasy.webpush import WebPush, b64u, b64u_decode, generate_vapid_keys
from src.storage.models import FantasyPushSubscription


def _browser_keys():
    """Simula o par de chaves e o segredo que o navegador gera numa assinatura push."""
    key = ec.generate_private_key(ec.SECP256R1())
    pub = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return key, b64u(pub), b64u(os.urandom(16))


def _decrypt(body: bytes, ua_key, ua_pub_b64: str, auth_b64: str) -> bytes:
    """Decifra como o navegador (RFC 8291) para provar que a criptografia está correta."""
    salt, idlen = body[:16], body[20]
    as_pub = body[21:21 + idlen]
    ciphertext = body[21 + idlen:]
    shared = ua_key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))
    ikm = HKDF(hashes.SHA256(), 32, b64u_decode(auth_b64),
               b"WebPush: info\x00" + b64u_decode(ua_pub_b64) + as_pub).derive(shared)
    cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
    plain = AESGCM(cek).decrypt(nonce, ciphertext, None)
    assert plain.endswith(b"\x02")
    return plain[:-1]


def test_webpush_encryption_and_vapid(monkeypatch):
    priv, pub = generate_vapid_keys()
    push = WebPush(priv, "mailto:teste@example.com")
    assert push.enabled and push.public_key == pub
    ua_key, ua_pub, auth = _browser_keys()
    sent = {}

    class Resp:
        status_code = 201

    def fake_post(url, content, headers, timeout):
        sent.update(url=url, body=content, headers=headers)
        return Resp()

    monkeypatch.setattr("src.fantasy.webpush.httpx.post", fake_post)
    sub = {"endpoint": "https://push.example.com/abc", "keys": {"p256dh": ua_pub, "auth": auth}}
    assert push.send(sub, {"title": "Oi", "body": "teste"}) == 201
    assert json.loads(_decrypt(sent["body"], ua_key, ua_pub, auth)) == {"title": "Oi", "body": "teste"}

    # Cabeçalho VAPID: JWT ES256 assinado pela chave do servidor, com a chave pública correta
    m = re.match(r"vapid t=([^,]+), k=(.+)", sent["headers"]["Authorization"])
    jwt, k = m.groups()
    assert k == pub
    head, claims, sig = jwt.split(".")
    assert json.loads(b64u_decode(claims))["aud"] == "https://push.example.com"
    raw = b64u_decode(sig)
    der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    server_pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b64u_decode(pub))
    server_pub.verify(der, f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))  # levanta se inválida


def test_login_lockout(session):
    svc = FantasyService(session)
    svc.register("joao", "segredo1", "J")
    for _ in range(5):
        with pytest.raises(FantasyError, match="incorretos"):
            svc.login("joao", "errada")
    with pytest.raises(FantasyError, match="Muitas tentativas"):
        svc.login("joao", "segredo1")  # bloqueado mesmo com a senha certa


def test_password_reset_by_email(session):
    svc = FantasyService(session)
    mailer.OUTBOX.clear()
    user, old_token = svc.register("maria", "segredo1", "M", email="Maria@Example.com")
    assert user.email == "maria@example.com"
    with pytest.raises(FantasyError):
        svc.register("outra", "segredo1", "O", email="maria@example.com")  # e-mail único
    assert svc.request_password_reset("nao-existe", "https://x/app") is False
    assert svc.request_password_reset("maria@example.com", "https://x/app") is True
    link = re.search(r"https://x/app/#/redefinir/(\S+)", mailer.OUTBOX[-1].get_content()).group(1)
    with pytest.raises(FantasyError):
        svc.reset_password("token-errado-123", "novasenha")
    _, new_token = svc.reset_password(link, "novasenha")
    assert svc.user_by_token(old_token) is None and svc.user_by_token(new_token) is user
    with pytest.raises(FantasyError):
        svc.reset_password(link, "outra123")  # link só vale uma vez
    svc.login("maria", "novasenha")


def test_notify_round_and_cleanup(session, monkeypatch):
    svc = FantasyService(session)
    a, _ = svc.register("pushuser", "segredo1", "P")
    _, ua_pub, auth = _browser_keys()
    svc.subscribe_push(a, {"endpoint": "https://push.example.com/ok", "keys": {"p256dh": ua_pub, "auth": auth}})
    svc.subscribe_push(a, {"endpoint": "https://push.example.com/gone", "keys": {"p256dh": ua_pub, "auth": auth}})
    with pytest.raises(FantasyError):
        svc.subscribe_push(a, {"endpoint": "http://inseguro", "keys": {}})
    calls = []

    def fake_send(self, sub, data, ttl=86400):
        calls.append(data)
        return 410 if sub["endpoint"].endswith("gone") else 201

    monkeypatch.setattr(WebPush, "send", fake_send)
    res = svc.process_round()
    priv, _ = generate_vapid_keys()
    assert svc.notify_round_closed(res["round_id"], WebPush(priv)) == 1
    assert "mercado aberto" in calls[0]["body"].lower()
    assert [s.endpoint for s in session.query(FantasyPushSubscription)] == ["https://push.example.com/ok"]
    assert svc.notify_round_closed(res["round_id"], WebPush(None)) == 0 or not os.environ.get("VAPID_PRIVATE_KEY")
