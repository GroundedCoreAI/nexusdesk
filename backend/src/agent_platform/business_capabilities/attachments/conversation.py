"""Workspace file selection. Callers serialize writes on the conversation row."""

from uuid import UUID

from agent_platform.core_platform.platform_services.persistence.store import DomainError, many, one

from . import service


async def context(c, identity, cid: UUID) -> dict:
    params = dict(cid=cid, **service.owner(identity))
    selection = await one(
        c,
        """SELECT revision,attachment_ids FROM workspace_conversation_attachments
        WHERE conversation_id=:cid AND tenant_id=:tenant AND business_id=:business
        AND workspace_id=:workspace AND principal_id=:principal""",
        **params,
    )
    if selection is None:
        # A legacy conversation may end with a failed, attachment-free retry.
        legacy = await one(
            c,
            """SELECT m.run_id FROM conversation_messages m
            JOIN runtime_runs r ON r.id=m.run_id AND r.conversation_id=m.conversation_id
            WHERE m.conversation_id=:cid AND m.role='user'
            AND EXISTS (SELECT 1 FROM workspace_attachment_bindings b
                JOIN workspace_attachments ON id=b.attachment_id
                WHERE b.run_id=m.run_id AND """
            + service.OWNED
            + """)
            ORDER BY m.seq DESC LIMIT 1""",
            **params,
        )
        if not legacy:
            return {"revision": 0, "items": []}
        ids = await many(
            c,
            """SELECT attachment_id FROM workspace_attachment_bindings
            WHERE run_id=:rid ORDER BY attachment_id""",
            rid=legacy["run_id"],
        )
        selected = [row["attachment_id"] for row in ids]
    else:
        selected = selection["attachment_ids"]
    items = await many(
        c,
        """SELECT id,name,size_bytes,status,chars,outline->'artifact' AS artifact FROM workspace_attachments
        WHERE id=ANY(CAST(:ids AS uuid[])) AND status='ready' AND """
        + service.OWNED
        + " ORDER BY array_position(CAST(:ids AS uuid[]),id)",
        ids=selected,
        **service.owner(identity),
    )
    return {"revision": selection["revision"] if selection else 0, "items": items}


async def save(c, identity, cid: UUID, ids: list[UUID]) -> int:
    result = await one(
        c,
        """INSERT INTO workspace_conversation_attachments AS s
        (conversation_id,tenant_id,business_id,workspace_id,principal_id,attachment_ids)
        VALUES (:cid,:tenant,:business,:workspace,:principal,CAST(:ids AS uuid[]))
        ON CONFLICT (conversation_id,tenant_id,business_id,workspace_id,principal_id)
        DO UPDATE SET attachment_ids=excluded.attachment_ids,revision=s.revision+1,updated_at=now()
        RETURNING revision""",
        cid=cid,
        ids=ids,
        **service.owner(identity),
    )
    return result["revision"]


async def replace(c, identity, cid: UUID, ids: list[UUID], revision: int) -> dict:
    params = service.owner(identity)
    conv = await one(
        c,
        """SELECT id FROM runtime_conversations WHERE id=:cid AND channel='workspace'
        AND tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
        AND authorization_owner_id::text=:principal FOR UPDATE""",
        cid=cid,
        **params,
    )
    if not conv:
        raise DomainError("not_found", 404)
    current = await context(c, identity, cid)
    if current["revision"] != revision:
        raise DomainError("attachment_context_changed", 409)
    service.check_ids(ids)
    total = 0
    for aid in sorted(ids):
        item = await service.owned(c, identity, aid, lock=" FOR SHARE")
        if item["status"] != "ready":
            raise DomainError("attachment_not_ready", 409)
        total += item["size_bytes"]
    if total > 100 * 1024**2:
        raise DomainError("attachments_too_large", 413)
    await save(c, identity, cid, ids)
    return await context(c, identity, cid)


async def bind_turn(c, identity, cid: UUID, rid: UUID, additions, revision: int | None) -> None:
    service.check_ids(additions)
    current = await context(c, identity, cid)
    if revision is not None and revision != current["revision"]:
        raise DomainError("attachment_context_changed", 409)
    prior = [x["id"] for x in current["items"]]
    ids = list(dict.fromkeys([*prior, *additions]))
    if ids:
        await service.bind(c, identity, rid, ids)
        if not current["revision"] or ids != prior:
            await save(c, identity, cid, ids)
