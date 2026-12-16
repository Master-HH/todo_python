import base64
import hashlib
import hmac
import json
from datetime import timedelta

from django.conf import settings
from django.utils import timezone


def _encode_part(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def _decode_part(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _create_signed_token(payload_data, expires_at):
    header = _encode_part(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload_data["exp"] = int(expires_at.timestamp())
    payload = _encode_part(json.dumps(payload_data, separators=(",", ":")).encode())
    signature = hmac.new(settings.SECRET_KEY.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
    return f"{header}.{payload}.{_encode_part(signature)}"


def create_token(user):
    return _create_signed_token(
        {"sub": str(user.uuid), "tv": user.token_version, "typ": "access"},
        timezone.now() + timedelta(days=7),
    )


def create_recovery_token(user):
    return _create_signed_token(
        {"sub": str(user.uuid), "tv": user.token_version, "typ": "recovery"},
        timezone.now() + timedelta(minutes=15),
    )


def decode_token(token):
    try:
        header, payload, signature = token.split(".")
        expected = hmac.new(settings.SECRET_KEY.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest()
        received = _decode_part(signature)
        if not hmac.compare_digest(expected, received):
            return None
        data = json.loads(_decode_part(payload))
        if int(data["exp"]) < int(timezone.now().timestamp()):
            return None
        return data
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
