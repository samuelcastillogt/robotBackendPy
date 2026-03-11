from sqlalchemy import JSON, Column, DateTime, String, Table, Text, func, MetaData


metadata = MetaData()

web_flows = Table(
    "web_flows",
    metadata,
    Column("flow_id", String(64), primary_key=True),
    Column("name", String(255), nullable=False),
    Column("target_url", Text, nullable=True),
    Column("environment", String(100), nullable=True),
    Column("blocks", JSON, nullable=False),
    Column("updated_at", DateTime, nullable=False, server_default=func.now(), onupdate=func.now()),
)
