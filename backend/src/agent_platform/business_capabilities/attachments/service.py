import json
from pathlib import PurePath
from uuid import UUID

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    execute,
    many,
    one,
    required,
)

TEXT = {
    "txt",
    "md",
    "markdown",
    "log",
    "csv",
    "tsv",
    "json",
    "jsonl",
    "ndjson",
    "xml",
    "yaml",
    "yml",
    "html",
    "htm",
    "css",
    "scss",
    "less",
    "vue",
    "js",
    "jsx",
    "ts",
    "tsx",
    "mjs",
    "cjs",
    "py",
    "java",
    "go",
    "rs",
    "c",
    "h",
    "cpp",
    "hpp",
    "cc",
    "cs",
    "php",
    "rb",
    "swift",
    "kt",
    "sql",
    "sh",
    "ps1",
    "ini",
    "conf",
    "cfg",
    "toml",
    "properties",
    "srt",
    "vtt",
    "ass",
}
IMAGES = {"jpg", "jpeg", "png"}
OFFICE = {"docx", "xlsx", "pdf", "pptx"}
PUBLIC = "id,name,size_bytes,status,error,chars,parts,outline,expires_at"
OWNED = """tenant_id=:tenant AND business_id=:business AND workspace_id=:workspace
 AND principal_id=:principal AND status <> 'deleted' AND (expires_at IS NULL OR expires_at>clock_timestamp())"""


def limits(name):
    ext = PurePath(name).suffix[1:].lower()
    if (
        not name.strip()
        or len(name) > 180
        or any(ord(ch) < 32 or ch in "/\\:" for ch in name)
        or ext not in TEXT | IMAGES | OFFICE
    ):
        raise DomainError("invalid_attachment_name", 422)
    return ext, (2 if ext in TEXT else 20 if ext in IMAGES else 50) * 1024**2


def owner(identity):
    if not identity:
        raise DomainError("attachment_identity_required", 403)
    return {
        "tenant": identity.tenant_id,
        "business": identity.business_id,
        "workspace": identity.workspace_id,
        "principal": identity.principal_id,
    }


async def list_owned(c, identity, query: str, status: str | None, offset: int, limit: int) -> dict:
    rows = await many(
        c,
        """SELECT id,name,size_bytes,status,error,chars,parts,created_at,expires_at,outline->'artifact' AS artifact
        FROM workspace_attachments WHERE """
        + OWNED
        + """ AND strpos(lower(name),lower(:query)) > 0
        AND (:status = '' OR status=:status)
        ORDER BY created_at DESC,id DESC LIMIT :limit OFFSET :offset""",
        **owner(identity),
        query=query,
        status=status or "",
        limit=limit + 1,
        offset=offset,
    )
    for row in rows:
        if not row["artifact"]:
            row.pop("artifact")
    return {"items": rows[:limit], "has_more": len(rows) > limit}


async def owned(c, identity, aid, fields=PUBLIC, lock=""):
    return required(
        await one(
            c,
            f"SELECT {fields} FROM workspace_attachments WHERE id=:aid AND " + OWNED + lock,
            aid=aid,
            **owner(identity),
        ),
        "attachment_not_found",
    )


def check_ids(ids, parent=None):
    if len(ids) > 10 or len(set(ids)) != len(ids):
        raise DomainError("invalid_attachment_ids", 422)
    if parent is not None and not set(map(str, ids)) <= set(parent.get("attachment_ids", ())):
        raise DomainError("attachment_denied", 403)


async def bind(c, identity, rid, ids):
    if not ids:
        return
    check_ids(ids)
    total = 0
    for aid in sorted(ids):
        item = await owned(c, identity, aid, lock=" FOR UPDATE")
        if item["status"] != "ready":
            raise DomainError("attachment_not_ready", 409)
        total += item["size_bytes"]
        if total > 100 * 1024**2:
            raise DomainError("attachments_too_large", 413)
        await execute(
            c, "INSERT INTO workspace_attachment_bindings VALUES (:rid,:aid)", rid=rid, aid=aid
        )
        await execute(
            c,
            "UPDATE workspace_attachments SET expires_at=NULL WHERE id=:aid AND outline->'artifact' IS NULL",
            aid=aid,
        )
    await execute(
        c,
        """UPDATE runtime_runs SET config=jsonb_set(config,'{attachment_ids}',CAST(:ids AS jsonb))
        WHERE id=:rid""",
        ids=json.dumps(list(map(str, ids))),
        rid=rid,
    )


async def history_files(c, identity, rows):
    targets = {r["run_id"]: r for r in rows if r.get("run_id") and r["role"] == "user"}
    replies = {r["run_id"]: r for r in rows if r.get("run_id") and r["role"] == "assistant"}
    if identity and replies:
        for item in await many(
            c,
            """
            SELECT a.id,a.name,a.chars,a.size_bytes,a.status,a.outline->'artifact' AS artifact,
                   r.run_id FROM workspace_attachments a
            JOIN codex_artifacts v ON v.id=a.id
            JOIN codex_sandbox_runs r ON r.correlation_id=v.correlation_id
            WHERE r.run_id=ANY(CAST(:runs AS uuid[])) AND r.status='succeeded'
              AND a.status='ready' AND a.tenant_id=:tenant AND a.business_id=:business
              AND a.workspace_id=:workspace AND a.principal_id=:principal
              AND a.expires_at>clock_timestamp() ORDER BY a.created_at,a.id
        """,
            runs=list(replies),
            **owner(identity),
        ):
            replies[item.pop("run_id")].setdefault("attachments", []).append(item)
    if not identity or not targets:
        return
    for item in await many(
        c,
        """SELECT b.run_id,a.id,a.name,a.chars,a.size_bytes,a.status,a.outline->'artifact' AS artifact FROM workspace_attachments a
        JOIN workspace_attachment_bindings b ON b.attachment_id=a.id
        WHERE b.run_id=ANY(CAST(:runs AS uuid[])) AND """
        + OWNED
        + " ORDER BY a.created_at",
        runs=list(targets),
        **owner(identity),
    ):
        targets[item.pop("run_id")].setdefault("attachments", []).append(item)


async def read(c, aid: UUID, start=1, count=3, query=None, start_page=None, end_page=None):
    if query:
        # Only the prefix needed for a boundary hit is appended. Offset zero
        # starts a new parsed page, never a continuation of the previous one.
        rows = await many(
            c,
            """
            SELECT x.n,x.content,x.location,
              CASE WHEN strpos(lower(x.content),lower(:term))=0 THEN
                substr(y.content,1,length(:term)-1) ELSE '' END AS continuation
            FROM workspace_attachment_chunks x
            LEFT JOIN workspace_attachment_chunks y
              ON y.attachment_id=x.attachment_id AND y.n=x.n+1
              AND CAST(y.location->>'offset' AS integer)>0
            WHERE x.attachment_id=:aid AND x.n>=:start
              AND strpos(lower(x.content || coalesce(substr(y.content,1,length(:term)-1),'')),
                         lower(:term))>0
            ORDER BY x.n LIMIT :lim""",
            aid=aid,
            start=start,
            term=query,
            lim=count + 1,
        )
        return {
            "chunks": rows[:count],
            "next_chunk": rows[count]["n"] if len(rows) > count else None,
        }
    rows = await many(
        c,
        """SELECT n,content,location FROM workspace_attachment_chunks
        WHERE attachment_id=:aid AND n>=:start
        AND (:page=0 OR CAST(location->>'page_num' AS integer) BETWEEN :page AND :last)
        ORDER BY n LIMIT :lim""",
        aid=aid,
        start=start,
        page=start_page or 0,
        last=end_page or start_page or 0,
        lim=count + 1,
    )
    return {"chunks": rows[:count], "next_chunk": rows[count]["n"] if len(rows) > count else None}
