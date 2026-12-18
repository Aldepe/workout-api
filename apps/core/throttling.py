"""Atomic fixed-window rate limiting on Redis (ADR-0013).

DRF's SimpleRateThrottle keeps a list of timestamps and updates it with a
non-atomic GET + SET, so concurrent bursts overshoot the limit. Here each
window is a single Redis counter updated with INCR, which is atomic across
threads, processes and API replicas.
"""

import logging

from django.core.cache import cache
from rest_framework.permissions import SAFE_METHODS
from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle

logger = logging.getLogger(__name__)


class AtomicFixedWindowThrottle(SimpleRateThrottle):
    cache = cache

    def get_rate(self) -> str | None:
        # Read at request time (not import time) so per-environment overrides apply.
        return api_settings.DEFAULT_THROTTLE_RATES.get(self.scope)

    def allow_request(self, request, view) -> bool:
        if self.rate is None:
            return True
        key = self.get_cache_key(request, view)
        if key is None:
            return True

        self.now = self.timer()
        window = int(self.now // self.duration)
        self.window_ends_at = (window + 1) * self.duration
        bucket = f"{key}:{window}"

        try:
            # ADD = SET NX EX: creates this window's counter once; INCR is atomic.
            self.cache.add(bucket, 0, timeout=self.duration + 1)
            try:
                count = self.cache.incr(bucket)
            except ValueError:  # The key expired between ADD and INCR.
                self.cache.add(bucket, 1, timeout=self.duration + 1)
                count = 1
        except Exception:
            # Fail open: an unavailable Redis must not take the whole API down.
            logger.warning("throttle unavailable for %s, allowing request", key, exc_info=True)
            return True
        return count <= self.num_requests

    def wait(self) -> float:
        return max(self.window_ends_at - self.now, 0)


class UserReadThrottle(AtomicFixedWindowThrottle):
    scope = "user_read"

    def get_cache_key(self, request, view) -> str | None:
        if not request.user.is_authenticated or request.method not in SAFE_METHODS:
            return None
        return f"throttle:{self.scope}:{request.user.pk}"


class UserWriteThrottle(AtomicFixedWindowThrottle):
    scope = "user_write"

    def get_cache_key(self, request, view) -> str | None:
        if not request.user.is_authenticated or request.method in SAFE_METHODS:
            return None
        return f"throttle:{self.scope}:{request.user.pk}"


class AnonThrottle(AtomicFixedWindowThrottle):
    scope = "anon"

    def get_cache_key(self, request, view) -> str | None:
        if request.user.is_authenticated:
            return None
        # get_ident honours NUM_PROXIES (TRUSTED_PROXY_COUNT): X-Forwarded-For
        # is only trusted for the hops added by our own proxies.
        return f"throttle:{self.scope}:{self.get_ident(request)}"


class AuthThrottle(AtomicFixedWindowThrottle):
    """Strict per-IP limit for register and login: slows down brute force."""

    scope = "auth"

    def get_cache_key(self, request, view) -> str | None:
        return f"throttle:{self.scope}:{self.get_ident(request)}"
