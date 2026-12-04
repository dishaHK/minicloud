from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings


def rate_key(request) -> str:
    # limit per API key when one is sent, otherwise per IP address
    return request.headers.get("x-api-key") or get_remote_address(request)


limiter = Limiter(key_func=rate_key, default_limits=[settings.rate_limit])