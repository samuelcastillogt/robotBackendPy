from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import get_session
from .execution import FlowRunner
from .repositories import FlowRepository
from .schemas import CatalogResponse, FlowModel, FlowResponse, ReorderRequest
from .service import ActionRegistry, FlowService

app = FastAPI(title="Robot Motor", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


registry = ActionRegistry()


async def get_flow_service(session=Depends(get_session)):
    repository = FlowRepository(session)
    return FlowService(repository, registry)


@app.get("/api/health")
async def health():
    settings = get_settings()
    return {"status": "ok", "database": settings.database_url}


@app.get("/api/actions", response_model=CatalogResponse)
async def list_actions(service: FlowService = Depends(get_flow_service)):
    return CatalogResponse(actions=service.registry.list())


@app.get("/api/flows/{flow_id}", response_model=FlowResponse)
async def get_flow(flow_id: str, service: FlowService = Depends(get_flow_service)):
    return await service.get_flow(flow_id)


@app.put("/api/flows/{flow_id}", response_model=FlowResponse)
async def save_flow(flow_id: str, payload: FlowModel, service: FlowService = Depends(get_flow_service)):
    if payload.flowId != flow_id:
        raise HTTPException(status_code=400, detail="FlowId mismatch")
    return await service.save_flow(payload)


@app.patch("/api/flows/{flow_id}/reorder", response_model=FlowResponse)
async def reorder_flow(flow_id: str, payload: list[ReorderRequest], service: FlowService = Depends(get_flow_service)):
    return await service.reorder(flow_id, payload)


@app.post("/api/flows/{flow_id}/execute")
async def execute_flow(flow_id: str, service: FlowService = Depends(get_flow_service)):
    runner = FlowRunner(service)
    result = await runner.execute(flow_id)
    if result.status == "error":
        raise HTTPException(status_code=500, detail=result.model_dump())
    return result
