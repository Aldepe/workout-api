import logging

from django.core.cache import cache
from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthView(APIView):
    """Readiness probe: reports whether the API can reach its dependencies.

    Returns 200 when PostgreSQL and Redis respond, 503 otherwise, so a load
    balancer or orchestrator can stop routing traffic to an unhealthy instance.
    """

    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes: list = []  # Probes from load balancers must never be throttled.

    def get(self, request: Request) -> Response:
        checks = {
            "database": self._check_database(),
            "redis": self._check_redis(),
        }
        healthy = all(value == "ok" for value in checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=200 if healthy else 503,
        )

    @staticmethod
    def _check_database() -> str:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            return "ok"
        except Exception:
            logger.exception("Health check: database unreachable")
            return "error"

    @staticmethod
    def _check_redis() -> str:
        try:
            cache.set("health:ping", "pong", timeout=5)
            return "ok" if cache.get("health:ping") == "pong" else "error"
        except Exception:
            logger.exception("Health check: redis unreachable")
            return "error"
