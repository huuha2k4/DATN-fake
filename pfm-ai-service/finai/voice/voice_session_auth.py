"""Voice ticket/lease storage and explicit Spring session validation."""
import asyncio
import hmac
import json
import time
import uuid
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field
from redis.exceptions import RedisError

NAMESPACE = "finai:voice:ws:v1"
SECRET_HEADER = "X-FinAI-Voice-Secret"

MINT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], 30) end
if count > 6 then return 0 end
return redis.call('SET', KEYS[2], ARGV[1], 'NX', 'PX', ARGV[2])
"""

COMPARE = """
if redis.call('GET', KEYS[1]) ~= ARGV[1] then return 0 end
if ARGV[2] == 'delete' then return redis.call('DEL', KEYS[1]) end
return redis.call('EXPIRE', KEYS[1], ARGV[2])
"""


class SessionIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1, le=1)
    purpose: str = Field(pattern="^voice_ws$")
    userId: str = Field(pattern=r"^[0-9a-f-]{36}$")
    sessionId: str = Field(pattern=r"^[0-9a-f-]{36}$")
    sessionVersion: int = Field(ge=0)
    accessExpiresAtMs: int = Field(gt=0)
    ticket_mode: Literal["compat", "input", "conversation"] = Field(default="compat", exclude=True)

    @property
    def remaining(self):
        return self.accessExpiresAtMs / 1000 - time.time()


class Registration(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    identity: SessionIdentity
    mode: Literal["compat", "input", "conversation"] = "compat"


def trusted(headers, secret):
    values = headers.getlist(SECRET_HEADER)
    return (len(values) == 1 and len(secret.encode()) >= 32
            and hmac.compare_digest(values[0].encode(), secret.encode()))


class VoiceSessionAuth:
    def __init__(self, redis, spring_url, secret, ticket_ttl, lease_ttl, timeout, http=None):
        self.redis = redis
        self.url = spring_url.rstrip("/") + "/api/internal/v1/voice/session/validate"
        self.secret = secret
        self.ticket_ttl = ticket_ttl
        self.lease_ttl = lease_ttl
        self.timeout = timeout
        self.http = http or httpx.AsyncClient(timeout=timeout, trust_env=False, follow_redirects=False)

    async def register(self, request):
        ttl = min(self.ticket_ttl * 1000, int(request.identity.remaining * 1000))
        if ttl <= 0:
            return False
        return await self.redis.eval(MINT, 2, f"{NAMESPACE}:mint:{request.identity.userId}",
                                     f"{NAMESPACE}:ticket:{request.digest}",
                                     json.dumps(dict(request.identity.model_dump(), ticket_mode=request.mode)), ttl)

    async def consume(self, digest):
        value = await self.redis.getdel(f"{NAMESPACE}:ticket:{digest}")
        if not value:
            return None
        try:
            identity = SessionIdentity.model_validate(json.loads(value))
        except (ValueError, TypeError):
            return None
        return identity if identity.remaining > 0 else None

    async def acquire(self, identity):
        key = f"{NAMESPACE}:lease:{identity.userId}"
        token = uuid.uuid4().hex
        if await self.redis.set(key, token, nx=True, ex=self.lease_ttl):
            return key, token
        return None

    async def renew(self, lease):
        return bool(await self.redis.eval(COMPARE, 1, *lease, str(self.lease_ttl)))

    async def release(self, lease):
        await self.redis.eval(COMPARE, 1, *lease, "delete")

    async def validate(self, identity):
        if identity.remaining <= 0:
            return False
        try:
            result = await asyncio.wait_for(self.http.post(
                self.url, json=identity.model_dump(), headers={SECRET_HEADER: self.secret}), self.timeout)
            return result.status_code == 204 and identity.remaining > 0
        except (httpx.HTTPError, asyncio.TimeoutError):
            return False

    async def close(self):
        await self.http.aclose()
        await self.redis.aclose()


AUTH_ERRORS = (RedisError, asyncio.TimeoutError, OSError)
