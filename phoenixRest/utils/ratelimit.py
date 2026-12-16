import logging

log = logging.getLogger(__name__)

RATE_LIMITED_MESSAGE = "Too many attempts. Please try again later"


def rate_limit_redis_key(rate_limit_key, ip):
    return f"ratelimit:{rate_limit_key}:{ip}"


def rate_limit(request, rate_limit_key, expiry, limit=5):
    """Count attempts per keyword and client IP; return True above the limit.

    The window lasts ``expiry`` seconds from the first attempt.
    """
    key = rate_limit_redis_key(rate_limit_key, request.client_addr)

    # Give new counters an expiry without resetting an existing window.
    request.redis.set(key, 0, ex=expiry, nx=True)
    count = request.redis.incr(key)

    exceeded = count > limit
    log.info(
        "Rate limit %s for %s: %s/%s in %ss, %s",
        rate_limit_key, request.client_addr, count, limit, expiry,
        'exceeded' if exceeded else 'allowed'
    )
    return exceeded
