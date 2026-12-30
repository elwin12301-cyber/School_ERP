"""Google sign-in (OpenID Connect) with PKCE and full ID token checks."""

import time
from dataclasses import dataclass
from typing import Any

import httpx
from authlib.integrations.httpx_client import OAuth2Client
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet

from erp.core.settings import get_settings

ISSUERS = ["https://accounts.google.com", "accounts.google.com"]


class GoogleError(Exception):
    pass


@dataclass(frozen=True)
class Claims:
    sub: str
    email: str
    email_verified: bool
    hosted_domain: str | None


def redirect_uri() -> str:
    settings = get_settings()
    return f"{settings.origin(settings.auth_host)}/api/v1/auth/google/callback"


def _client() -> OAuth2Client:
    settings = get_settings()
    return OAuth2Client(
        settings.google_client_id,
        settings.google_client_secret.get_secret_value(),
        scope="openid email",
        redirect_uri=redirect_uri(),
        code_challenge_method="S256",
        timeout=10,
    )


def configured() -> bool:
    settings = get_settings()
    return bool(settings.google_client_id and settings.google_client_secret.get_secret_value())


def authorization_url(state: str, nonce: str, verifier: str) -> str:
    with _client() as client:
        url, _ = client.create_authorization_url(
            get_settings().google_authorize_url,
            state=state,
            nonce=nonce,
            code_verifier=verifier,
            prompt="select_account",
        )
    return str(url)


def exchange(code: str, verifier: str, nonce: str) -> Claims:
    settings = get_settings()
    try:
        with _client() as client:
            token = client.fetch_token(settings.google_token_url, code=code, code_verifier=verifier)
        keys = httpx.get(settings.google_keys_url, timeout=10)
        keys.raise_for_status()
        decoded = jwt.decode(
            token["id_token"], KeySet.import_key_set(keys.json()), algorithms=["RS256"]
        )
        jwt.JWTClaimsRegistry(
            now=int(time.time()),
            leeway=60,
            iss={"essential": True, "values": ISSUERS},
            aud={"essential": True, "value": settings.google_client_id},
            exp={"essential": True},
            iat={"essential": True},
            sub={"essential": True},
            nonce={"essential": True, "value": nonce},
        ).validate(decoded.claims)
    except (httpx.HTTPError, JoseError, KeyError, ValueError) as error:
        raise GoogleError(type(error).__name__) from None
    except Exception as error:  # Authlib raises its own unrelated error types
        raise GoogleError(type(error).__name__) from None
    claims: dict[str, Any] = decoded.claims
    return Claims(
        sub=str(claims["sub"]),
        email=str(claims.get("email", "")),
        email_verified=claims.get("email_verified") is True,
        hosted_domain=claims.get("hd"),
    )
