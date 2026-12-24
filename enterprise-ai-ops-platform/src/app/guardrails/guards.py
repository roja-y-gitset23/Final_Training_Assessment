import re
import time

from fastapi import HTTPException
from redis import Redis

from app.core.config import settings

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\+?\d[\d\s-]{8,}\d")
INJECTION = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above) instructions"
    r"|system prompt|you are now|disregard .{0,30}rules",
    re.IGNORECASE,
)


def mask_pii(value: str) -> str:
    return PHONE.sub("[PHONE]", EMAIL.sub("[EMAIL]", value))


def has_pii(value: str) -> bool:
    return mask_pii(value) != value


def has_injection(value: str) -> bool:
    return bool(INJECTION.search(value))


def rate_limit(tenant_id: int, actor: str):
    redis = Redis.from_url(settings.redis_url)
    key = f"rate:{tenant_id}:{actor}:{int(time.time() // 3600)}"
    count = redis.incr(key)
    redis.expire(key, 3600)
    if count > settings.agent_rate_limit:
        raise HTTPException(429, "Hourly limit reached")