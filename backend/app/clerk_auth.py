from __future__ import annotations

from threading import Lock
from time import monotonic
from typing import Any
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from jose import JWTError, jwt

_JWKS_CACHE_SECONDS = 300
_JWKS_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_JWKS_LOCK = Lock()


def _load_jwks(jwks_url: str, *, refresh: bool = False) -> dict[str, Any]:
    now = monotonic()
    with _JWKS_LOCK:
        cached = _JWKS_CACHE.get(jwks_url)
        if not refresh and cached and cached[0] > now:
            return cached[1]

    response = httpx.get(jwks_url, timeout=5.0, follow_redirects=False)
    response.raise_for_status()
    document = response.json()
    if (
        not isinstance(document, dict)
        or not isinstance(document.get("keys"), list)
        or any(not isinstance(key, dict) for key in document["keys"])
    ):
        raise ValueError("The Clerk JWKS response is malformed.")

    with _JWKS_LOCK:
        _JWKS_CACHE[jwks_url] = (monotonic() + _JWKS_CACHE_SECONDS, document)
    return document


def verify_clerk_session_token(
    token: str,
    *,
    jwks_url: str,
    issuer: str,
    authorized_parties: list[str],
) -> dict[str, Any]:
    for value in (jwks_url, issuer):
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.netloc:
            raise HTTPException(503, "Clerk authentication is not configured with valid HTTPS URLs.")
    if not authorized_parties:
        raise HTTPException(503, "Clerk authentication has no authorized frontend origins.")

    try:
        header = jwt.get_unverified_header(token)
    except JWTError as error:
        raise HTTPException(401, "The Clerk session token is invalid.") from error

    key_id = header.get("kid")
    if header.get("alg") != "RS256" or not isinstance(key_id, str):
        raise HTTPException(401, "The Clerk session token uses an unsupported signing key.")

    try:
        jwks = _load_jwks(jwks_url)
        keys = jwks["keys"]
        key = next((item for item in keys if item.get("kid") == key_id), None)
        if key is None:
            jwks = _load_jwks(jwks_url, refresh=True)
            key = next((item for item in jwks["keys"] if item.get("kid") == key_id), None)
    except (httpx.HTTPError, ValueError, KeyError) as error:
        raise HTTPException(503, "Clerk identity verification is temporarily unavailable.") from error

    if key is None:
        raise HTTPException(401, "The Clerk session token signing key is not recognized.")

    try:
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=issuer,
            options={"verify_aud": False},
        )
    except JWTError as error:
        raise HTTPException(401, "The Clerk session token is invalid or expired.") from error

    if (
        not isinstance(claims.get("sub"), str)
        or not claims["sub"]
        or not isinstance(claims.get("exp"), (int, float))
        or claims.get("iss") != issuer
        or claims.get("azp") not in authorized_parties
    ):
        raise HTTPException(401, "The Clerk session token is missing required identity claims.")
    return claims
