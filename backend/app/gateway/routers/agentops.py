"""User-scoped FlowLens AgentOps run index."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from app.gateway.authz import require_permission
from app.gateway.deps import (
    get_current_tenant_id,
    get_current_user,
    get_run_event_store,
    get_run_manager,
)
from deerflow.runtime import RunRecord, RunStatus
from deerflow.runtime.diagnostics import build_diagnostics_response
from deerflow.runtime.runs.cursor import InvalidRunCursor, decode_run_cursor, encode_run_cursor

router = APIRouter(prefix="/api/agentops", tags=["agentops"])
logger = logging.getLogger(__name__)


def _run_summary(record: RunRecord) -> dict[str, Any]:
    status = getattr(record.status, "value", record.status)
    return {
        "run_id": record.run_id,
        "thread_id": record.thread_id,
        "status": str(status),
        "created_at": record.created_at,
        "updated_at": record.updated_at,
        "model_name": record.model_name,
        "total_tokens": record.total_tokens,
        "llm_call_count": record.llm_call_count,
        "message_count": record.message_count,
    }


async def _run_summary_with_diagnostics(record: RunRecord, event_store: Any) -> dict[str, Any]:
    """Enrich the list view without redefining raw run lifecycle status.

    A run may complete its outer loop successfully after an unrecovered tool
    incident. The index exposes that derived incident separately so the UI can
    show an operator-facing error state while retaining the factual run status.
    """

    summary = _run_summary(record)
    try:
        events = await event_store.list_events(record.thread_id, record.run_id, limit=5000)
        summary["diagnostic_category"] = build_diagnostics_response(
            record,
            events,
            limit=5000,
        )["failure_attribution"]["primary_cause"]
    except Exception:
        logger.warning("Could not derive AgentOps incident for run %s", record.run_id, exc_info=True)
        summary["diagnostic_category"] = None
    return summary


@router.get("/runs")
@require_permission("runs", "read")
async def list_agentops_runs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    cursor: str | None = Query(default=None),
    status: RunStatus | None = Query(default=None),
    thread_id: str | None = Query(default=None, min_length=1),
    started_after: datetime | None = Query(default=None),
    started_before: datetime | None = Query(default=None),
) -> dict[str, Any]:
    """Return recent runs owned by the authenticated user."""

    if cursor is not None:
        try:
            decode_run_cursor(cursor)
        except InvalidRunCursor as exc:
            raise HTTPException(status_code=422, detail="Malformed run cursor") from exc

    user_id = await get_current_user(request)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    tenant_id = get_current_tenant_id(request)
    records = await get_run_manager(request).list_recent(
        user_id=user_id,
        tenant_id=tenant_id,
        thread_id=thread_id,
        limit=limit + 1,
        cursor=cursor,
        status=status.value if status is not None else None,
        started_after=started_after.isoformat() if started_after is not None else None,
        started_before=started_before.isoformat() if started_before is not None else None,
    )
    has_more = len(records) > limit
    page_records = records[:limit]
    next_cursor = None
    if has_more and page_records:
        last = page_records[-1]
        next_cursor = encode_run_cursor(last.created_at, last.run_id)
    event_store = get_run_event_store(request)
    semaphore = asyncio.Semaphore(8)

    async def _enrich(record: RunRecord) -> dict[str, Any]:
        async with semaphore:
            return await _run_summary_with_diagnostics(record, event_store)

    return {
        "items": await asyncio.gather(*(_enrich(record) for record in page_records)),
        "has_more": has_more,
        "next_cursor": next_cursor,
    }


@router.get("/runs/{run_id}")
@require_permission("runs", "read")
async def get_agentops_run(
    run_id: str,
    request: Request,
) -> dict[str, Any]:
    """Return an owner-safe stable run summary for MCP consumers."""
    user_id = await get_current_user(request)
    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )
    record = await get_run_manager(request).get(
        run_id,
        user_id=user_id,
        tenant_id=get_current_tenant_id(request),
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return _run_summary(record)
