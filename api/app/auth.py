"""JWT authentication and region-based authorization for the lab API."""
import os
import time
import uuid

import bcrypt
import jwt
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

PRIVATE_KEY_FILE = os.environ.get("JWT_PRIVATE_KEY_FILE", "/run/secrets/jwt/jwt_private.pem")
PUBLIC_KEY_FILE = os.environ.get("JWT_PUBLIC_KEY_FILE", "/run/secrets/jwt/jwt_public.pem")
ISS = "https://auth.musiwatch.local/"
AUD = "musiwatch-api"
TTL = 900
router = APIRouter(prefix="/v1/auth", tags=["auth"])


def _read_key(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


PRIVATE_KEY = _read_key(PRIVATE_KEY_FILE)
PUBLIC_KEY = _read_key(PUBLIC_KEY_FILE)


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


def find_user(username: str) -> dict | None:
    # Local import avoids circular import: sync imports current_user.
    from psycopg.rows import dict_row
    from .sync import pool
    if pool is None:
        raise HTTPException(503, "database tidak tersedia")
    with pool.connection() as conn:
        return conn.cursor(row_factory=dict_row).execute(
            "SELECT id, username, password_hash, role, region FROM users WHERE username = %s",
            (username,),
        ).fetchone()


@router.post("/login")
def login(body: Login):
    if not PRIVATE_KEY:
        raise HTTPException(503, "kunci autentikasi tidak tersedia")
    user = find_user(body.username)
    # Keep the response identical for unknown users and wrong passwords.
    valid = bool(user and bcrypt.checkpw(body.password.encode(), user["password_hash"].encode()))
    if not valid:
        raise HTTPException(401, "username atau kata sandi salah")
    now = int(time.time())
    claims = {
        "sub": user["id"], "role": user["role"], "region": user["region"],
        "iss": ISS, "aud": AUD, "iat": now, "exp": now + TTL,
        "jti": str(uuid.uuid4()),
    }
    return {
        "access_token": jwt.encode(claims, PRIVATE_KEY, algorithm="RS256"),
        "token_type": "Bearer", "expires_in": TTL,
    }


def current_user(authorization: str | None = Header(default=None)) -> dict:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "token tidak ada", headers={"WWW-Authenticate": "Bearer"})
    if not PUBLIC_KEY:
        raise HTTPException(503, "kunci autentikasi tidak tersedia")
    try:
        claims = jwt.decode(
            token, PUBLIC_KEY, algorithms=["RS256"], audience=AUD, issuer=ISS,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
        if claims.get("role") not in {"petugas", "supervisor", "admin"}:
            raise jwt.InvalidTokenError("role tidak valid")
        return claims
    except jwt.PyJWTError:
        raise HTTPException(401, "token tidak valid", headers={"WWW-Authenticate": "Bearer"})


def require_station_access(station_region: str, user: dict) -> None:
    if user.get("role") != "admin" and station_region != user.get("region"):
        raise HTTPException(403, "stasiun di luar wilayah Anda")
