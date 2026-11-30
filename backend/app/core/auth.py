# Shared password, session, Origin/CSRF and rate-limit controls. Passwords use Argon2id; opaque
# session/reset tokens use peppered HMAC digests for database lookup. Authentication identifies
# a user, while route/service owner filters authorize each record.

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request
from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.db.models import AuthSession, RateLimitBucket, User
from app.db.session import get_autocommit_session

PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65_536, parallelism=2, hash_len=32)
DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash("SCAMGUARD timing-only password")


# Immutable pair of the validated User and AuthSession returned to route dependencies; it is not
# a client-provided identity.
@dataclass(frozen=True)
class AuthenticatedSession:
    user: User
    session: AuthSession


# Return a salted Argon2id hash of a supplied password. Verification uses the hash metadata; the
# original password is not recoverable by decryption.
def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


# Return whether the password matches the stored hash. Invalid or mismatched hashes become False
# rather than leaking library-specific errors.
def verify_password(password_hash: str, password: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


# Perform password-hash work for an unknown account to reduce the obvious timing difference from
# a wrong-password login; this is not a guarantee of identical timing.
def verify_dummy_password(password: str) -> None:
    verify_password(DUMMY_PASSWORD_HASH, password)


# Return a SHA-256 HMAC using the server-only pepper and supplied secret. High-entropy tokens
# need lookup digests, whereas human passwords need the slower password hasher.
def secret_hash(request: Request, value: str) -> str:
    pepper = request.app.state.settings.auth_token_pepper.get_secret_value().encode()
    return hmac.new(pepper, value.encode(), hashlib.sha256).hexdigest()


# Generate 32 random bytes encoded for URLs/cookies. Unpredictability matters because possessing
# a raw session or reset token grants its associated authority.
def new_secret() -> str:
    return secrets.token_urlsafe(32)


# Derive the same CSRF token for the lifetime of this raw session. It is sent in response JSON
# and held in frontend memory; another session receives a different token.
def session_csrf_token(request: Request, raw_session: str) -> str:
    # Domain separation makes this token unrecoverable from the stored session digest.
    # Stable within a session so restoring another tab does not invalidate its peers.
    return secret_hash(request, f"csrf-session-v1:{raw_session}")


# Require an exact configured Origin header, rejecting missing origins too. This complements
# CSRF tokens; it is not a substitute for session validation.
def require_allowed_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin not in request.app.state.settings.cors_origins:
        raise ApiError(403, "ORIGIN_NOT_ALLOWED", "This request origin is not allowed.")


# Use a separate autocommit session for authentication so its reads/last-used updates do not
# interfere with the analysis service's explicit transaction or repeatable-read snapshot. Each of
# its operations is a single statement, so autocommit keeps them atomic.
Database = Annotated[Session, Depends(get_autocommit_session, use_cache=False)]


# Digest the cookie, join it to its user and reject missing, expired, idle or revoked sessions
# with 401. A session idle for longer than session_idle_minutes is revoked. Refresh last_used_at
# at most once per five minutes and return the validated pair.
def require_authenticated_session(request: Request, session: Database) -> AuthenticatedSession:
    raw_token = request.cookies.get(request.app.state.settings.session_cookie_name)
    if not raw_token:
        raise ApiError(401, "AUTHENTICATION_REQUIRED", "Sign in to continue.")
    token_hash = secret_hash(request, raw_token)
    row = session.execute(
        select(AuthSession, User)
        .join(User, User.id == AuthSession.user_id)
        .where(AuthSession.token_hash == token_hash)
    ).one_or_none()
    now = datetime.now(UTC)
    if row is None or row.AuthSession.revoked_at is not None or row.AuthSession.expires_at <= now:
        raise ApiError(401, "INVALID_SESSION", "Your session is no longer valid. Sign in again.")
    auth_session = row.AuthSession
    idle_limit = timedelta(minutes=request.app.state.settings.session_idle_minutes)
    if auth_session.last_used_at <= now - idle_limit:
        auth_session.revoked_at = now
        session.commit()
        raise ApiError(
            401,
            "INVALID_SESSION",
            "Your session ended after a period of inactivity. Sign in again.",
        )
    if auth_session.last_used_at <= now - timedelta(minutes=5):
        auth_session.last_used_at = now
        session.commit()
    return AuthenticatedSession(user=row.User, session=auth_session)


# Require a valid session, allowed Origin and matching token digest. Constant-time comparison
# avoids simple prefix timing leakage; return the session for the route to use.
def require_csrf(
    request: Request,
    authenticated: Annotated[AuthenticatedSession, Depends(require_authenticated_session)],
) -> AuthenticatedSession:
    require_allowed_origin(request)
    header_token = request.headers.get("x-csrf-token")
    if not header_token or not secrets.compare_digest(
        secret_hash(request, header_token), authenticated.session.csrf_token_hash
    ):
        raise ApiError(
            403, "CSRF_VALIDATION_FAILED", "Security validation failed. Refresh and try again."
        )
    return authenticated


# Increment a database bucket for scope plus discriminator, committing the attempt even if it is
# denied. A single INSERT ... ON CONFLICT DO UPDATE serializes concurrent increments across
# workers through the bucket's row lock. Exceeding the fixed window budget raises 429 with
# Retry-After.
def enforce_rate_limit(
    request: Request,
    session: Session,
    *,
    scope: str,
    discriminator: str,
    limit: int,
    window: timedelta,
) -> None:
    key_hash = secret_hash(request, f"rate:{scope}:{discriminator}")
    now = datetime.now(UTC)
    # One atomic upsert replaces lock + read + write. ON CONFLICT DO UPDATE locks the bucket row,
    # so concurrent increments are serialised exactly as the former advisory lock did, and a
    # race on the first insert falls through to the update instead of failing.
    buckets = RateLimitBucket.__table__
    expired = buckets.c.window_started_at <= now - window
    statement = (
        insert(buckets)
        .values(key_hash=key_hash, scope=scope, window_started_at=now, request_count=1)
        .on_conflict_do_update(
            index_elements=[buckets.c.key_hash],
            set_={
                "window_started_at": case((expired, now), else_=buckets.c.window_started_at),
                "request_count": case((expired, 1), else_=buckets.c.request_count + 1),
            },
        )
        .returning(buckets.c.request_count, buckets.c.window_started_at)
    )
    request_count, window_started_at = session.execute(statement).one()
    session.commit()
    if request_count > limit:
        retry_after = max(1, int((window_started_at + window - now).total_seconds()))
        raise ApiError(
            429,
            "RATE_LIMITED",
            "Too many attempts. Please wait and try again.",
            headers={"Retry-After": str(retry_after)},
        )
