from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class SelectorConfig(BaseModel):
    strategy: str = Field(default="css")
    value: str


class FlowBlock(BaseModel):
    blockId: str
    actionType: str
    displayOrder: int
    parameters: Dict[str, Any]
    outputs: Optional[Dict[str, Any]] = None
    status: Literal["draft", "ready", "error", "disabled"] | None = "draft"


class FlowModel(BaseModel):
    flowId: str
    name: str
    targetUrl: Optional[str] = None
    environment: Optional[str] = None
    blocks: List[FlowBlock] = Field(default_factory=list)
    updatedAt: Optional[datetime] = None


class FlowResponse(FlowModel):
    pass


class CatalogParameter(BaseModel):
    key: str
    label: str
    kind: str
    required: bool | None = False
    placeholder: Optional[str] = None
    description: Optional[str] = None
    options: Optional[List[Dict[str, str]]] = None
    defaultValue: Optional[Any] = None


class ActionDefinition(BaseModel):
    code: str
    name: str
    description: str
    category: str
    icon: Optional[str] = None
    parameters: List[CatalogParameter]
    outputs: Optional[List[str]] = None


class CatalogResponse(BaseModel):
    actions: List[ActionDefinition]


class ReorderRequest(BaseModel):
    blockId: str
    newOrder: int


class ExecutionResult(BaseModel):
    flowId: str
    startedAt: datetime
    completedAt: datetime
    status: Literal["success", "error"]
    screenshotBase64: Optional[str] = None
    message: Optional[str] = None
    steps: List["ExecutionStep"] = Field(default_factory=list)


class ExecutionStep(BaseModel):
    blockId: str
    actionType: str
    status: Literal["success", "error"]
    message: Optional[str] = None


ExecutionResult.update_forward_refs()
