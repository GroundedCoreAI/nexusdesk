"""Insert a queued row using only the columns present at revisions 0057 and 0058."""

from uuid import uuid4

from sqlalchemy import text


async def legacy_run(engine, tenant, external_id):
    # The current admission path requires later authorization and stream tables.
    async with engine.begin() as conn:
        args = {"tenant": tenant, "external": external_id, "cid": uuid4(), "rid": uuid4()}
        await conn.execute(
            text("""INSERT INTO runtime_conversations
            (id,tenant_id,external_id,business_id,workspace_id)
            VALUES (:cid,:tenant,:external,'customer-service','default')"""),
            args,
        )
        return (
            (
                await conn.execute(
                    text("""INSERT INTO runtime_runs
            (id,tenant_id,conversation_id,business_id,workspace_id,input,config,status,queue_expires_at)
            VALUES (:rid,:tenant,:cid,'customer-service','default','migration compatibility','{}','queued',
                    now()+interval '120 seconds') RETURNING id,status"""),
                    args,
                )
            )
            .mappings()
            .one()
        )
