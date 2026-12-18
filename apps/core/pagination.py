from rest_framework.pagination import CursorPagination


class DefaultCursorPagination(CursorPagination):
    """Cursor pagination (ADR-0008).

    Ordered by a deterministic, unique-enough key so that pages stay stable
    while new rows are inserted, and cost stays constant at any depth.
    """

    ordering = ("-created_at", "-id")
    page_size_query_param = "page_size"
    max_page_size = 100
