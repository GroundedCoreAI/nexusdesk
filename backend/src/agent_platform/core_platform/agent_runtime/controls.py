"""Durable one-turn mailbox. A claimed command is never replayed after a crash."""

import json
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from ..agent_execution.reliability.ownership import ExecutionOwnership
from ..agent_execution.security.redaction import SecretRedactor
from ..platform_services.persistence.store import DomainError, execute, many, one

_LIVE = """r.status='running' AND r.owner IS NOT NULL AND NOT r.cancel_requested
    AND r.lease_until>clock_timestamp() AND r.lease_epoch=x.epoch"""


async def controls_for_runs(conn: AsyncConnection, ids: list[UUID]) -> list[dict]:
    return await many(
        conn,
        f"""SELECT x.id,x.run_id,x.turn,x.kind,x.display,x.state,x.expires_at
        FROM runtime_controls x JOIN runtime_runs r ON r.id=x.run_id
        WHERE x.run_id=ANY(CAST(:ids AS uuid[])) AND {_LIVE}
        AND x.expires_at>now() AND (x.state IN ('open','pending','queued','sending')
          OR (x.state IN ('failed','delivered') AND x.updated_at>now()-interval '15 seconds'))
        ORDER BY x.created_at""",
        ids=ids,
    )


async def submit_control(
    engine: AsyncEngine,
    run_id: UUID,
    actor: str,
    turn: UUID,
    client_id: UUID,
    interaction: UUID | None,
    decision: str,
    value: str | None,
) -> dict:
    if value is not None and ("\x00" in value or SecretRedactor().redact_text(value) != value):
        raise DomainError("invalid_control", 422)
    async with engine.begin() as conn:
        channel = await one(
            conn,
            f"""SELECT x.* FROM runtime_runs r JOIN runtime_controls x
            ON x.run_id=r.id WHERE r.id=:id AND r.authorization_owner_id::text=:actor AND {_LIVE}
            AND x.id=:turn AND x.kind='channel' AND x.state='open' AND x.expires_at>now()
            FOR UPDATE OF r,x""",
            id=run_id,
            turn=turn,
            actor=actor,
        )
        if not channel:
            raise DomainError("control_turn_closed", 409)
        previous = await one(
            conn,
            """SELECT id,turn,kind,state,decision FROM runtime_controls
            WHERE run_id=:run AND client_id=:client""",
            run=run_id,
            client=client_id,
        )
        if previous:
            if (
                previous["turn"] != turn
                or previous["decision"] != decision
                or (previous["id"] != interaction if interaction else previous["kind"] != "steer")
            ):
                raise DomainError("control_id_conflict", 409)
            return {"id": previous["id"], "state": previous["state"]}
        params = {
            "run": run_id,
            "turn": turn,
            "epoch": channel["epoch"],
            "client": client_id,
            "actor": actor,
            "decision": decision,
            "value": value,
        }
        if interaction is None:
            if not channel["display"].get("steer") or decision != "steer" or not value:
                raise DomainError("control_disabled", 403)
            row = await one(
                conn,
                """INSERT INTO runtime_controls
              (id,run_id,turn,epoch,kind,state,actor,client_id,decision,answer,expires_at)
              SELECT :id,:run,:turn,:epoch,'steer','queued',:actor,:client,:decision,:value,now()+interval '30 seconds'
              WHERE (SELECT count(*) FROM runtime_controls WHERE turn=:turn AND kind='steer') < 32
              RETURNING id,state""",
                id=uuid4(),
                **params,
            )
        else:
            if decision not in ("approve_once", "deny", "answer") or (decision == "answer") != bool(
                value
            ):
                raise DomainError("invalid_control", 422)
            row = await one(
                conn,
                """UPDATE runtime_controls SET client_id=:client,actor=:actor,
                state='queued',updated_at=now(),decision=:decision,answer=:value
                WHERE id=:id AND run_id=:run AND turn=:turn AND epoch=:epoch AND state='pending'
                AND expires_at>clock_timestamp() AND ((kind='input' AND :decision IN ('answer','deny'))
                 OR (kind IN ('command','file') AND (:decision='deny' OR
                 (:decision='approve_once' AND display->>'allow'='true'))))
                RETURNING id,state""",
                id=interaction,
                **params,
            )
        if not row:
            raise DomainError("interaction_unavailable", 409)
        return row


async def expire_controls(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await execute(
            conn,
            f"""UPDATE runtime_controls x SET answer=NULL,display='{{}}',
            state=CASE WHEN state='sending' THEN 'uncertain' ELSE 'expired' END,updated_at=now()
            FROM runtime_runs r WHERE r.id=x.run_id AND x.state IN ('pending','open','queued','sending')
            AND (x.expires_at<=now() OR NOT ({_LIVE}))""",
        )


class TurnMailbox:
    def __init__(self, engine: AsyncEngine, ownership: ExecutionOwnership) -> None:
        self.engine = engine
        self.run_id = ownership.run_id
        self.turn = uuid4()
        self.params = {
            "run": ownership.run_id,
            "owner": ownership.owner,
            "epoch": ownership.lease_epoch,
            "turn": self.turn,
        }

    async def _guard(self, conn: AsyncConnection) -> None:
        if not await one(
            conn,
            """SELECT id FROM runtime_runs WHERE id=:run AND owner=:owner
            AND lease_epoch=:epoch AND lease_until>clock_timestamp() AND status='running'
            AND NOT cancel_requested FOR UPDATE""",
            **self.params,
        ):
            raise DomainError("control_lease_lost", 409)

    async def create(self, kind: str, display: dict, seconds: int) -> UUID:
        key = self.turn if kind == "channel" else uuid4()
        async with self.engine.begin() as conn:
            await self._guard(conn)
            await execute(
                conn,
                """INSERT INTO runtime_controls
                (id,run_id,turn,epoch,kind,state,display,expires_at)
                VALUES(:id,:run,:turn,:epoch,:kind,:state,CAST(:display AS jsonb),
                now()+make_interval(secs=>:seconds))""",
                **self.params,
                id=key,
                kind=kind,
                display=json.dumps(display),
                state="open" if kind == "channel" else "pending",
                seconds=seconds,
            )
        return key

    async def claim(self) -> dict | None:
        async with self.engine.begin() as conn:
            await self._guard(conn)
            return await one(
                conn,
                """UPDATE runtime_controls SET state='sending',updated_at=now()
                WHERE id=(SELECT id FROM runtime_controls WHERE turn=:turn AND state='queued'
                AND expires_at>clock_timestamp() ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED)
                RETURNING id,kind,decision,answer""",
                **self.params,
            )

    async def settle(self, key: UUID, state: str) -> None:
        async with self.engine.begin() as conn:
            await execute(
                conn,
                """UPDATE runtime_controls SET state=:state,answer=NULL,display='{}',
                updated_at=now() WHERE id=:id AND turn=:turn AND state IN ('pending','queued','sending')""",
                **self.params,
                id=key,
                state=state,
            )

    async def close(self) -> None:
        async with self.engine.begin() as conn:
            await execute(
                conn,
                """UPDATE runtime_controls SET answer=NULL,display='{}',updated_at=now(),
                state=CASE WHEN state='sending' THEN 'uncertain' ELSE 'closed' END
                WHERE turn=:turn AND state IN ('open','pending','queued','sending')""",
                **self.params,
            )
