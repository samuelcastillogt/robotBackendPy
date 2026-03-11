from __future__ import annotations

from typing import Optional

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.ext.asyncio import AsyncSession

from .models import web_flows
from .schemas import FlowModel


class FlowRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, flow_id: str) -> Optional[FlowModel]:
        result = await self.session.execute(select(web_flows).where(web_flows.c.flow_id == flow_id))
        row = result.first()
        if not row:
            return None

        data = row._mapping
        return FlowModel(
            flowId=data["flow_id"],
            name=data["name"],
            targetUrl=data["target_url"],
            environment=data["environment"],
            blocks=data["blocks"] or [],
            updatedAt=data["updated_at"],
        )

    async def upsert(self, flow: FlowModel) -> FlowModel:
        stmt = mysql_insert(web_flows).values(
            flow_id=flow.flowId,
            name=flow.name,
            target_url=flow.targetUrl,
            environment=flow.environment,
            blocks=[block.model_dump() for block in flow.blocks],
            updated_at=flow.updatedAt or datetime.utcnow(),
        )

        update_stmt = stmt.on_duplicate_key_update(
            name=stmt.inserted.name,
            target_url=stmt.inserted.target_url,
            environment=stmt.inserted.environment,
            blocks=stmt.inserted.blocks,
            updated_at=stmt.inserted.updated_at,
        )

        await self.session.execute(update_stmt)
        await self.session.commit()
        return flow
