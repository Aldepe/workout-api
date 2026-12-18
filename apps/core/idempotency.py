"""Idempotent creation for DRF viewsets (ADR-0002, ADR-0012).

Layers, from fastest to most reliable:
1. Stored response in Redis: a retry gets the original response back.
2. Redis lock (SET NX): a concurrent duplicate gets 409 while the first runs.
3. UNIQUE (user, idempotency_key) in PostgreSQL: the last line of defence when
   Redis lost the key or is down.
"""

import hashlib
import json
import uuid

from django.db import IntegrityError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from . import safe_cache

HEADER = "Idempotency-Key"
REPLAY_HEADER = "Idempotent-Replayed"
RESPONSE_TTL = 24 * 60 * 60
LOCK_TTL = 30


def request_fingerprint(data) -> str:
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


class IdempotentCreateMixin:
    """Requires `Idempotency-Key` on create and guarantees at most one effect per key.

    The view must implement `find_by_idempotency_key(key)` and accept
    `idempotency_key` / `idempotency_fingerprint` in `perform_create`.
    """

    def create(self, request: Request, *args, **kwargs) -> Response:
        key = self._parse_key(request)
        fingerprint = request_fingerprint(request.data)
        base = f"idem:{request.user.pk}:{key}"

        stored = safe_cache.get(base)
        if stored is not None:
            return self._replay_stored(stored, fingerprint)

        # Fail open if Redis is down: the DB constraint still prevents duplicates.
        if not safe_cache.add(f"{base}:lock", 1, LOCK_TTL, default_on_error=True):
            return Response(
                {"detail": "Ya hay una petición en curso con esta Idempotency-Key."},
                status=status.HTTP_409_CONFLICT,
                headers={"Retry-After": "1"},
            )
        try:
            # Double-check: the request holding the lock may have just finished.
            stored = safe_cache.get(base)
            if stored is not None:
                return self._replay_stored(stored, fingerprint)
            existing = self.find_by_idempotency_key(key)
            if existing is not None:
                return self._replay_instance(existing, fingerprint)

            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            try:
                self.perform_create(
                    serializer, idempotency_key=key, idempotency_fingerprint=fingerprint
                )
            except IntegrityError:
                existing = self.find_by_idempotency_key(key)
                if existing is None:
                    raise
                return self._replay_instance(existing, fingerprint)

            response = Response(serializer.data, status=status.HTTP_201_CREATED)
            safe_cache.set(
                base,
                {"fingerprint": fingerprint, "status": response.status_code, "body": response.data},
                RESPONSE_TTL,
            )
            return response
        finally:
            safe_cache.delete(f"{base}:lock")

    @staticmethod
    def _parse_key(request: Request) -> uuid.UUID:
        raw = request.headers.get(HEADER)
        if not raw:
            raise ValidationError({HEADER: "Cabecera obligatoria (UUID por intención de crear)."})
        try:
            return uuid.UUID(raw)
        except ValueError:
            raise ValidationError({HEADER: "Debe ser un UUID válido."}) from None

    @staticmethod
    def _mismatch() -> Response:
        return Response(
            {"detail": "Esta Idempotency-Key ya se usó con un cuerpo distinto."},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    def _replay_stored(self, stored: dict, fingerprint: str) -> Response:
        if stored["fingerprint"] != fingerprint:
            return self._mismatch()
        return Response(stored["body"], status=stored["status"], headers={REPLAY_HEADER: "true"})

    def _replay_instance(self, instance, fingerprint: str) -> Response:
        if instance.idempotency_fingerprint != fingerprint:
            return self._mismatch()
        body = self.get_serializer(instance).data
        return Response(body, status=status.HTTP_201_CREATED, headers={REPLAY_HEADER: "true"})
