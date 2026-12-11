import datetime
from enum import Enum
from typing import Any, Set

import bcrypt
import jwt

from mwdb.core.config import app_config

# Cost factor used for password hashing; the dummy hash below must match it
PASSWORD_HASH_ROUNDS = 12

# Password hash used when there is no real hash to compare against
# (non-existent user or user without a password set). Ensures that a failed
# login attempt always costs exactly one bcrypt check, so the response time
# can't reveal whether a user exists (timing-based user enumeration).
_DUMMY_PASSWORD_HASH = bcrypt.hashpw(
    b"invalid", bcrypt.gensalt(PASSWORD_HASH_ROUNDS)
).decode("utf-8")


def dummy_password_check(password):
    """
    Perform a bcrypt comparison against a dummy hash that is guaranteed
    to fail. Used to equalize the cost of failed login attempts.
    """
    bcrypt.checkpw(password.encode("utf-8"), _DUMMY_PASSWORD_HASH.encode("utf-8"))


class AuthScope(Enum):
    session = "session"
    api_key = "api_key"
    set_password = "set_password"
    download_file = "download_file"


class DownloadType(Enum):
    raw = "raw"
    zip = "zip"


def generate_token(fields, scope, expiration=None):
    issued_at = datetime.datetime.now(tz=datetime.timezone.utc)
    token_claims = {
        **fields,
        "iat": issued_at,
        "aud": app_config.mwdb.base_url,
        "scope": scope.value,
    }

    if "login" in fields.keys():
        token_claims["sub"] = fields["login"]
    if expiration is not None:
        token_claims["exp"] = issued_at + datetime.timedelta(seconds=expiration)
    payload = {**fields, **token_claims}
    token = jwt.encode(payload, app_config.mwdb.secret_key, algorithm="HS512")
    return token


def verify_token(token: str, scope: AuthScope) -> Any:
    try:
        data = jwt.decode(
            token,
            key=app_config.mwdb.secret_key,
            algorithms=["HS512"],
            audience=app_config.mwdb.base_url,
            options={"verify_aud": True},
        )
        if data.get("scope") != scope.value:
            return None

        if scope.value != "download_file" and "sub" not in data:
            return None

    except jwt.InvalidTokenError:
        return None
    return data


def verify_legacy_token(token: str, required_fields: Set[str]) -> Any:
    try:
        data = jwt.decode(
            token,
            key=app_config.mwdb.secret_key,
            algorithms=["HS512"],
        )
        if set(data.keys()) != required_fields:
            return None

    except jwt.InvalidTokenError:
        return None
    return data
