"""Shared helpers for OpenAI-compatible HTTP and WebSocket backends."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

from pydantic import SecretStr

from guidellm.utils.imports import json

__all__ = [
    "FALLBACK_TIMEOUT",
    "build_headers",
    "format_ws_error",
    "read_api_key_file",
    "resolve_validate_kwargs",
]

# NOTE: This value is taken from httpx's default
FALLBACK_TIMEOUT = 5.0


API_KEY_FILE_MAX_BYTES = 4096
_API_KEY_FILE_ERROR = (
    "api_key_file must be an owner-only regular file, not a symlink, "
    "containing a single non-empty token of at most "
    f"{API_KEY_FILE_MAX_BYTES} bytes"
)


def build_headers(
    api_key: SecretStr | str | None,
    existing_headers: dict[str, str] | None = None,
) -> dict[str, str] | None:
    """
    Build headers with bearer authentication for OpenAI-compatible requests.

    Merges the Authorization bearer token (if ``api_key`` is set) with any
    existing headers. User-provided headers take precedence over the bearer token.

    :param api_key: Optional API key for Bearer authentication
    :param existing_headers: Optional headers to merge in
    :return: Headers dict, or ``None`` if there are no headers to send
    """
    headers: dict[str, str] = {}
    if api_key:
        if isinstance(api_key, SecretStr):
            api_key = api_key.get_secret_value()
        headers["Authorization"] = f"Bearer {api_key}"
    if existing_headers:
        headers = {**headers, **existing_headers}
    return headers or None


def read_api_key_file(path: Path) -> SecretStr:
    """
    Read a bearer token from an owner-only regular file.

    The path must not be a symlink, and the opened file must be the same regular
    file that was inspected, owned by the effective user, and free of group and
    other permission bits. Error messages never include file contents.

    :param path: Path to the token file
    :return: The token, stripped of surrounding whitespace
    :raises ValueError: If the file is unsafe, unreadable, too large, or does
        not hold a single printable token
    """
    try:
        before = os.lstat(path)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError(_API_KEY_FILE_ERROR)
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as handle:
            after = os.fstat(handle.fileno())
            if (
                not stat.S_ISREG(after.st_mode)
                or (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino)
                or after.st_mode & 0o077
                or (hasattr(os, "geteuid") and after.st_uid != os.geteuid())
            ):
                raise ValueError(_API_KEY_FILE_ERROR)
            data = handle.read(API_KEY_FILE_MAX_BYTES + 1)
    except OSError:
        raise ValueError(_API_KEY_FILE_ERROR) from None

    if len(data) > API_KEY_FILE_MAX_BYTES:
        raise ValueError(_API_KEY_FILE_ERROR)
    try:
        token = data.decode("utf-8").strip()
    except UnicodeDecodeError:
        raise ValueError(_API_KEY_FILE_ERROR) from None
    if not token or any(c.isspace() or not c.isprintable() for c in token):
        raise ValueError(_API_KEY_FILE_ERROR)
    return SecretStr(token)


def resolve_validate_kwargs(
    validate_backend: bool | str | dict[str, Any],
    target: str,
    api_routes: dict[str, str],
) -> dict[str, Any] | None:
    """
    Build ``httpx`` request keyword arguments from backend validation settings.

    ``validate_backend`` may be ``False``/equivalent (skip validation), ``True``
    (default ``GET`` against the ``/health`` route key), a route key present in
    ``api_routes`` (resolved to ``{target}/{path}``), a full URL string, or a
    ``dict`` that includes ``url`` and optionally ``method`` (default ``GET``).

    :return: Keyword arguments suitable for ``httpx.AsyncClient.request``, or
        ``None`` when validation is turned off.
    """
    raw = validate_backend
    if not raw:
        return None

    if raw is True:
        raw = "/health"

    if isinstance(raw, str):
        url = f"{target}/{api_routes[raw]}" if raw in api_routes else raw
        request_kwargs: dict[str, Any] = {"method": "GET", "url": url}
    elif isinstance(raw, dict):
        request_kwargs = raw
    else:
        request_kwargs = raw

    if not isinstance(request_kwargs, dict) or "url" not in request_kwargs:
        raise ValueError(
            "validate_backend must be a boolean, string, or dictionary and contain "
            f"a target URL. Got: {request_kwargs}"
        )

    if "method" not in request_kwargs:
        request_kwargs["method"] = "GET"

    return request_kwargs


def format_ws_error(err: Any) -> str:
    """
    Format a WebSocket error payload into a human-readable message.

    :param err: Error value from a realtime ``error`` event frame.
    :return: Message suitable for :class:`RuntimeError`.
    """
    if isinstance(err, dict):
        msg = err.get("message") or err.get("msg")
        code = err.get("code")
        parts = [str(p) for p in (code, msg) if p]
        if parts:
            return ": ".join(parts)
        try:
            raw = json.dumps(err)
            text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
            return text[:500]
        except (TypeError, ValueError):
            return repr(err)
    if err is None or err == "":
        return "WebSocket error"
    return str(err)
