"""Envio de e-mail (SMTP). Sem SMTP configurado, o conteúdo vai para o log (desenvolvimento)."""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

log = logging.getLogger(__name__)
# Último e-mail "enviado" quando não há SMTP (útil em testes e no modo de desenvolvimento)
OUTBOX: list[EmailMessage] = []


def smtp_configured() -> bool:
    return bool(os.environ.get("SMTP_HOST"))


def send_email(to: str, subject: str, text: str) -> bool:
    msg = EmailMessage()
    msg["From"] = os.environ.get("SMTP_FROM", "Fantasy Basquete <no-reply@localhost>")
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if not smtp_configured():
        OUTBOX.append(msg)
        del OUTBOX[:-20]
        log.warning("SMTP não configurado; e-mail para %s não enviado (conteúdo disponível só no servidor).", to)
        return False
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    user, password = os.environ.get("SMTP_USER"), os.environ.get("SMTP_PASSWORD")
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=15)
        else:
            server = smtplib.SMTP(host, port, timeout=15)
            server.starttls(context=ssl.create_default_context())
        with server:
            if user:
                server.login(user, password or "")
            server.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        log.error("Falha ao enviar e-mail: %s", exc)
        return False
