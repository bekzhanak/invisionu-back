from __future__ import annotations

import json
import logging
from urllib import error, request

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailServiceError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def send_email(*, to_email: str, subject: str, text: str, html: str | None = None) -> dict[str, object] | None:
    if not settings.resend_api_key:
        logger.warning("RESEND_API_KEY is not configured. Skipping email to %s.", to_email)
        return None

    payload: dict[str, object] = {
        "from": settings.email_from,
        "to": [to_email],
        "subject": subject,
        "text": text,
    }
    if html:
        payload["html"] = html

    req = request.Request(
        url="https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.resend_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=10) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise EmailServiceError(f"Resend rejected the email request: {detail}") from exc
    except error.URLError as exc:
        raise EmailServiceError(f"Resend request failed: {exc.reason}") from exc

    if not body:
        return None
    return json.loads(body)
