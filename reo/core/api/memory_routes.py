"""Authenticated HTTP routes for inspecting, editing, exporting, and deleting memories."""

from __future__ import annotations

import hmac
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from ..gateway import allowed_hosts


class MemoryPatchBody(BaseModel):
    content: str | None = Field(default=None, min_length=1, max_length=4000)
    tags: list[str] | None = None
    importance: float | None = Field(default=None, ge=0.0, le=1.0)


class MemoryBulkDeleteBody(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)
    confirm: str


def create_memory_router(hub: Any, port: int) -> APIRouter:
    router = APIRouter(prefix="/api/memory", tags=["memory"])

    def _require_auth(request: Request) -> None:
        host = request.headers.get("host", "")
        if host not in allowed_hosts(port):
            raise HTTPException(status_code=403, detail="Forbidden host")
        auth = request.headers.get("authorization", "")
        expected = f"Bearer {hub.token}".encode()
        if not hmac.compare_digest(auth.encode(), expected):
            raise HTTPException(status_code=401, detail="Unauthorized")

    def _audit(tool: str, args: dict[str, Any], tier: int = 1) -> None:
        try:
            hub.store.add_audit(
                run_id=f"mem-{uuid.uuid4().hex[:10]}",
                tool=tool,
                args=args,
                tier=tier,
                decision="allow",
                decided_by="user",
                status="ok",
            )
        except Exception:
            pass

    async def _notify_updated(action: str) -> None:
        try:
            await hub.broadcast({"type": "memory.updated", "action": action})
        except Exception:
            pass

    @router.get("")
    async def list_memories(
        request: Request,
        q: str = "",
        kind: str = "",
        tag: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        _require_auth(request)
        items, total = hub.memory.list_items(
            query=q,
            type_=kind or None,
            tag=tag or None,
            limit=limit,
            offset=offset,
        )
        return {"items": items, "total": total, "stats": hub.memory.stats()}

    @router.get("/export")
    async def export_memories(request: Request) -> Response:
        _require_auth(request)
        items = hub.memory.export_all()
        ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        _audit("memory.export", {"count": len(items)}, tier=0)
        payload = json.dumps({"exported_at": ts, "count": len(items), "items": items}, indent=2)
        return Response(
            content=payload,
            media_type="application/json",
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Disposition": f'attachment; filename="reo-memory-{ts}.json"',
            },
        )

    @router.get("/{memory_id}")
    async def get_memory(memory_id: str, request: Request) -> dict[str, Any]:
        _require_auth(request)
        item = hub.memory.get(memory_id)
        if not item:
            raise HTTPException(status_code=404, detail="Memory not found")
        return item

    @router.patch("/{memory_id}")
    async def patch_memory(memory_id: str, body: MemoryPatchBody, request: Request) -> dict[str, Any]:
        _require_auth(request)
        if body.content is None and body.tags is None and body.importance is None:
            raise HTTPException(status_code=400, detail="No fields to update")
        ok = hub.memory.update(
            memory_id,
            content=body.content.strip() if body.content is not None else None,
            importance=body.importance,
            tags=body.tags,
        )
        if not ok:
            raise HTTPException(status_code=404, detail="Memory not found")
        _audit("memory.update", {"id": memory_id, "fields": [k for k, v in body.model_dump().items() if v is not None]})
        await _notify_updated("update")
        updated = hub.memory.get(memory_id)
        assert updated is not None
        return updated

    @router.delete("/{memory_id}")
    async def delete_memory(memory_id: str, request: Request) -> dict[str, Any]:
        _require_auth(request)
        ok = hub.memory.forget(memory_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Memory not found")
        _audit("memory.delete", {"id": memory_id}, tier=2)
        await _notify_updated("delete")
        return {"deleted": True, "id": memory_id}

    @router.post("/bulk_delete")
    async def bulk_delete_memories(body: MemoryBulkDeleteBody, request: Request) -> dict[str, Any]:
        _require_auth(request)
        expected = f"DELETE {len(body.ids)}"
        if body.confirm.strip() != expected:
            raise HTTPException(status_code=400, detail=f"Confirmation must be '{expected}'")
        count = hub.memory.bulk_forget(body.ids)
        _audit("memory.bulk_delete", {"requested": len(body.ids), "deleted": count}, tier=2)
        await _notify_updated("bulk_delete")
        return {"deleted": count}

    return router
