from __future__ import annotations

from datetime import datetime
from typing import Iterable, List

from fastapi import HTTPException

from .repositories import FlowRepository
from .schemas import ActionDefinition, CatalogParameter, FlowBlock, FlowModel, ReorderRequest


class ActionRegistry:
    def __init__(self) -> None:
        self._actions = self._build_catalog()

    def _build_catalog(self) -> List[ActionDefinition]:
        return [
            ActionDefinition(
                code="web.navigate",
                name="Ir a URL",
                description="Carga una dirección específica",
                category="Navegación",
                icon="↗",
                parameters=[
                    CatalogParameter(
                        key="url",
                        label="URL",
                        kind="text",
                        required=True,
                        placeholder="https://",
                    ),
                    CatalogParameter(
                        key="waitFor",
                        label="Esperar hasta",
                        kind="enum",
                        defaultValue="load",
                        options=[
                            {"label": "Página cargada", "value": "load"},
                            {"label": "Red inactiva", "value": "networkidle"},
                        ],
                    ),
                ],
            ),
            ActionDefinition(
                code="web.findInput",
                name="Buscar input",
                description="Localiza un campo de entrada",
                category="Entradas",
                icon="⌕",
                parameters=[
                    CatalogParameter(
                        key="selector.strategy",
                        label="Estrategia",
                        kind="enum",
                        defaultValue="css",
                        options=[
                            {"label": "CSS", "value": "css"},
                            {"label": "XPath", "value": "xpath"},
                            {"label": "TestId", "value": "testId"},
                        ],
                    ),
                    CatalogParameter(
                        key="selector.value",
                        label="Selector",
                        kind="text",
                        required=True,
                        placeholder="input[name=email]",
                    ),
                    CatalogParameter(key="alias", label="Alias", kind="text"),
                ],
                outputs=["elementRef"],
            ),
            ActionDefinition(
                code="web.typeText",
                name="Ingresar texto",
                description="Escribe texto en un elemento",
                category="Entradas",
                icon="⌨",
                parameters=[
                    CatalogParameter(key="targetRef", label="Referencia", kind="text", required=True),
                    CatalogParameter(key="text", label="Texto", kind="textarea", required=True),
                    CatalogParameter(key="delayBetweenChars", label="Delay (ms)", kind="number", defaultValue=0),
                ],
            ),
            ActionDefinition(
                code="web.click",
                name="Click",
                description="Ejecuta un clic",
                category="Acciones",
                icon="🖱",
                parameters=[
                    CatalogParameter(key="targetRef", label="Referencia o selector", kind="text", required=True),
                    CatalogParameter(key="waitAfter", label="Espera luego (ms)", kind="number", defaultValue=0),
                ],
            ),
            ActionDefinition(
                code="web.pressEnter",
                name="Presionar Enter",
                description="Envía la tecla Enter sobre el elemento referenciado",
                category="Acciones",
                icon="↵",
                parameters=[
                    CatalogParameter(key="targetRef", label="Referencia", kind="text", required=True),
                    CatalogParameter(key="waitAfter", label="Espera luego (ms)", kind="number", defaultValue=0),
                ],
            ),
            ActionDefinition(
                code="web.assertVisible",
                name="Validar visibilidad",
                description="Verifica que un elemento se vea",
                category="Validaciones",
                icon="✔",
                parameters=[
                    CatalogParameter(key="selector.value", label="Selector", kind="text", required=True),
                    CatalogParameter(
                        key="selector.strategy",
                        label="Estrategia",
                        kind="enum",
                        defaultValue="css",
                        options=[
                            {"label": "CSS", "value": "css"},
                            {"label": "XPath", "value": "xpath"},
                        ],
                    ),
                    CatalogParameter(key="timeoutMs", label="Timeout (ms)", kind="number", defaultValue=5000),
                ],
            ),
        ]

    def list(self) -> List[ActionDefinition]:
        return self._actions

    def find(self, code: str) -> ActionDefinition | None:
        return next((action for action in self._actions if action.code == code), None)


class FlowService:
    def __init__(self, repository: FlowRepository, registry: ActionRegistry):
        self.repository = repository
        self.registry = registry

    async def get_flow(self, flow_id: str) -> FlowModel:
        flow = await self.repository.get(flow_id)
        if flow:
            return flow
        return FlowModel(flowId=flow_id, name="Nuevo flujo", blocks=[], updatedAt=datetime.utcnow())

    async def save_flow(self, flow: FlowModel) -> FlowModel:
        self._validate_flow(flow)
        flow.updatedAt = datetime.utcnow()
        return await self.repository.upsert(flow)

    async def reorder(self, flow_id: str, payload: Iterable[ReorderRequest]) -> FlowModel:
        flow = await self.get_flow(flow_id)
        order_map = {req.blockId: req.newOrder for req in payload}
        new_blocks: List[FlowBlock] = []
        for block in flow.blocks:
            if block.blockId not in order_map:
                raise HTTPException(status_code=400, detail=f"Bloque {block.blockId} no encontrado en el payload")
            new_blocks.append(block.copy(update={"displayOrder": order_map[block.blockId]}))

        new_blocks.sort(key=lambda b: b.displayOrder)
        normalized = [block.copy(update={"displayOrder": index + 1}) for index, block in enumerate(new_blocks)]
        flow.blocks = normalized
        return await self.save_flow(flow)

    def _validate_flow(self, flow: FlowModel) -> None:
        for block in flow.blocks:
            definition = self.registry.find(block.actionType)
            if not definition:
                raise HTTPException(status_code=400, detail=f"Acción {block.actionType} no existe")
            for param in definition.parameters:
                if param.required:
                    value = resolve_parameter(block.parameters, param.key)
                    if value in (None, ""):
                        raise HTTPException(status_code=400, detail=f"Parámetro {param.key} es requerido")


def resolve_parameter(bag: dict, key: str):
    if "." not in key:
        return bag.get(key)
    current = bag
    for part in key.split('.'):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current
